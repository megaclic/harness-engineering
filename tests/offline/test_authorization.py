import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from harness.control.authorization import (
    AuthorizationError, HumanApproval, confirm_locally, guard_transition, require_authorization,
)
from harness.control.contracts import Contracts, digest
from harness.control.ledger import Ledger
from tests.offline.fixtures import records, reference
from tests.offline.test_ledger import init_record, transition


def ref(record):
    return {"kind": record["kind"], "id": record["id"], "sha256": digest(record)}


class AuthorizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contracts = Contracts()

    def setUp(self):
        fixtures = {item["kind"]: item for item in records()}
        self.request = fixtures["Authorization"]
        self.policy = fixtures["ScopedPolicy"]
        self.risk = {**fixtures["RiskAssessment"], "checkpoint": "pre-execution"}
        self.request["bindings"] = [ref(self.risk), ref(self.policy)] + [
            reference(kind) for kind in ("Authorization", "Plan", "ProjectSnapshot", "Toolchain")
        ]
        self.key = bytes(range(32))
        self.now = datetime(2026, 11, 26, 12, 30, tzinfo=timezone.utc)

    def confirm(self, prompt=None):
        return confirm_locally(self.request, operator_id="owner", key=self.key, approved_risk=self.risk,
                               read_confirmation=prompt or (lambda _: "granted request-1"),
                               contracts=self.contracts)

    def context(self):
        return dict(operator_keys={"owner": self.key}, now=self.now, scoped_policy=self.policy,
                    phase="execution", scope=self.request["scope"], epoch=1, request_id="request-1",
                    expected_bindings=self.request["bindings"], approved_risk=self.risk,
                    current_risk=self.risk, contracts=self.contracts)

    def test_authenticates_the_exact_local_confirmation(self):
        prompts = []
        approval = self.confirm(lambda prompt: prompts.append(prompt) or "granted request-1")
        self.assertIn('"requestId":"request-1"', prompts[0])
        self.assertIn("Risk: Fast", prompts[0])
        self.assertEqual(require_authorization(self.request, approval, **self.context()), digest(self.request))
        for fake in (HumanApproval("0" * 64), "granted request-1"):
            with self.assertRaisesRegex(AuthorizationError, "receipt"):
                require_authorization(self.request, fake, **self.context())
        with self.assertRaisesRegex(AuthorizationError, "receipt"):
            require_authorization({**self.request, "id": "modified"}, approval, **self.context())
        with self.assertRaisesRegex(AuthorizationError, "confirmation"):
            self.confirm(lambda _: "cancel")

    def test_stale_scope_identity_and_artifact_bindings(self):
        approval = self.confirm()
        for change in (
            {"phase": "publication"}, {"epoch": 2}, {"request_id": "another"},
            {"scoped_policy": {**self.policy, "projectId": "other"}},
            {"scoped_policy": {**self.policy, "authorizedIssuerIds": ["another"]}},
            {"scope": {"operations": ["run-check"], "targets": ["elsewhere"]}},
            {"scope": {"operations": ["edit-local"], "targets": ["unit"]}},
            {"expected_bindings": self.request["bindings"][:-1]},
            {"revoked": [digest(self.request)]},
        ):
            with self.subTest(change=change), self.assertRaises(AuthorizationError):
                require_authorization(self.request, approval, **(self.context() | change))

    def test_confirmation_signs_the_displayed_copy_even_if_original_changes(self):
        original = dict(self.request)
        def response(prompt):
            self.request["id"] = "changed-after-display"
            return "granted request-1"
        approval = self.confirm(response)
        with self.assertRaisesRegex(AuthorizationError, "receipt"):
            require_authorization(self.request, approval, **self.context())
        self.assertEqual(require_authorization(original, approval, **self.context()), digest(original))

    def test_publication_binds_one_exact_destination(self):
        self.policy.update(phase="publication", scope={"operations": ["publish"], "targets": ["one", "two"]})
        self.risk["checkpoint"] = "pre-publication"
        self.request.update(phase="publication", scope=self.policy["scope"], bindings=[
            ref(self.risk), ref(self.policy), reference("ReleaseManifest"), reference("EvidenceSet")])
        context = self.context() | {"phase": "publication"}
        with self.assertRaisesRegex(AuthorizationError, "one exact target"):
            require_authorization(self.request, self.confirm(), **context)
        self.request["scope"] = {"operations": ["publish"], "targets": ["one"]}
        context = self.context() | {"phase": "publication"}
        self.assertEqual(require_authorization(self.request, self.confirm(), **context), digest(self.request))

    def test_expiration_boundary(self):
        approval = self.confirm()
        valid = self.context() | {"now": self.now.replace(hour=12, minute=0)}
        self.assertEqual(require_authorization(self.request, approval, **valid), digest(self.request))
        for hour in (11, 13):
            with self.assertRaisesRegex(AuthorizationError, "validity"):
                require_authorization(self.request, approval, **(valid | {"now": self.now.replace(hour=hour, minute=0)}))

    def test_higher_risk_requires_a_new_confirmation_and_unknown_blocks(self):
        approval = self.confirm()
        latest = {**self.risk, "checkpoint": "post-change", "id": "later-risk"}
        self.assertEqual(require_authorization(self.request, approval, **(
            self.context() | {"current_risk": latest})), digest(self.request))
        for change in ({"level": "Critical"}, {"blocking": True}, {"changeId": "other"}):
            with self.subTest(change=change), self.assertRaises(AuthorizationError):
                require_authorization(self.request, approval, **(self.context() | {"current_risk": latest | change}))
        self.risk["level"] = "Critical"
        self.request["bindings"][0] = ref(self.risk)
        self.assertEqual(require_authorization(self.request, self.confirm(), **self.context()), digest(self.request))

    def test_unknown_at_approval_time_is_not_repaired_by_a_later_clear_result(self):
        latest = dict(self.risk)
        self.risk["blocking"] = True
        self.request["bindings"][0] = ref(self.risk)
        with self.assertRaisesRegex(AuthorizationError, "risk blocks"):
            require_authorization(self.request, self.confirm(), **(self.context() | {"current_risk": latest}))

    def test_ledger_guard_requires_human_confirmation(self):
        self.policy.update(phase="requirements", scope={"operations": ["approve-requirements"], "targets": ["req"]})
        self.request.update(phase="requirements", scope=self.policy["scope"], expiresAt=None,
                            bindings=[ref(self.policy), reference("RequirementSet"), reference("DecisionSet")])
        approval = confirm_locally(self.request, operator_id="owner", key=self.key,
                                   read_confirmation=lambda _: "granted request-1", contracts=self.contracts)
        context = self.context()
        for field in ("phase", "epoch", "approved_risk", "current_risk"):
            del context[field]
        initial = init_record()
        event = transition(initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        event["refs"] = [ref(self.request)]
        with self.assertRaisesRegex(AuthorizationError, "outside the request"):
            guard_transition({**event, "refs": [reference("Authorization")]}, request=self.request,
                             approval=approval, target="req", **context)
        with tempfile.TemporaryDirectory() as temp:
            ledger = Ledger(Path(temp) / "state.db", contracts=self.contracts)
            ledger.append(initial)
            with self.assertRaisesRegex(AuthorizationError, "receipt"):
                ledger.append(event, check_guard=lambda entry: guard_transition(
                    entry, request=self.request, approval=None, target="req", **context))
            self.assertEqual(ledger.audit("pilot", "change-1")["state"], "DRAFT")
            ledger.append(event, check_guard=lambda entry: guard_transition(
                entry, request=self.request, approval=approval, target="req", **context))
            self.assertEqual(ledger.audit("pilot", "change-1")["state"], "REQUIREMENTS_APPROVED")
