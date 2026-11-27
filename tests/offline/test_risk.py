import unittest

from harness.control.contracts import Contracts, digest
from harness.control.risk import RiskError, assess_risk
from tests.offline.fixtures import records, reference


class RiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contracts = Contracts()

    def setUp(self):
        self.policy = next(item for item in records() if item["kind"] == "Policy")
        self.policy["rules"][0]["phases"] = ["plan", "execution"]
        self.policy["rules"][0]["floor"] = "Critical"
        self.inputs = [reference("ProjectSnapshot"), reference("Plan")]

    def assess(self, outcomes, **overrides):
        arguments = dict(assessment_id="risk-1", epoch=1, checkpoint="planning",
                         central_floor="Fast", inputs=self.inputs, contracts=self.contracts)
        return assess_risk(self.policy, outcomes, **(arguments | overrides))

    def test_reproducible_assessment_pins_policy_and_orders_sets(self):
        self.policy["rules"].append({**self.policy["rules"][0], "id": "another", "floor": "Standard"})
        outcomes = {"scope": "clear", "another": "matched"}
        result = self.assess(outcomes)
        self.assertEqual(result, self.assess(dict(reversed(list(outcomes.items()))),
                                             inputs=list(reversed(self.inputs))))
        self.assertEqual((result["level"], result["blocking"]), ("Standard", False))
        self.assertEqual(result["policy"], {"kind": "Policy", "id": self.policy["id"],
                                            "sha256": digest(self.policy)})
        self.assertEqual([signal["ruleId"] for signal in result["signals"]], ["another", "scope"])
        self.assertEqual(result["signals"][0]["observedIn"], result["inputs"])

    def test_uses_stricter_floor(self):
        self.assertEqual(self.assess({"scope": "clear"}, central_floor="Standard")["level"], "Standard")
        self.policy["floor"] = "Critical"
        self.assertEqual(self.assess({"scope": "clear"})["level"], "Critical")

    def test_escalates_and_preserves_level_within_epoch(self):
        fast = self.assess({"scope": "clear"})
        self.assertEqual(fast["level"], "Fast")
        critical = self.assess({"scope": "matched"}, previous=fast, checkpoint="post-change")
        self.assertEqual(critical["level"], "Critical")
        self.assertEqual(self.assess({"scope": "clear"}, previous=critical)["level"], "Critical")
        self.assertEqual(self.assess({"scope": "clear"}, previous=critical, epoch=2)["level"], "Fast")

    def test_missing_or_unknown_required_signal_blocks(self):
        for outcomes in ({}, {"scope": "unknown"}):
            with self.subTest(outcomes=outcomes):
                result = self.assess(outcomes)
                self.assertEqual((result["level"], result["blocking"]), ("Critical", True))
                self.assertEqual(result["signals"][0]["outcome"], "unknown")
                resolved = self.assess({"scope": "clear"}, previous=result)
                self.assertEqual((resolved["level"], resolved["blocking"]), ("Critical", False))

    def test_optional_unknown_does_not_block(self):
        self.policy["rules"][0]["required"] = False
        result = self.assess({})
        self.assertEqual((result["level"], result["blocking"]), ("Fast", False))
        self.assertEqual(result["signals"][0]["outcome"], "unknown")

    def test_all_checkpoints_select_their_exact_policy_phase(self):
        base = self.policy["rules"][0]
        self.policy["rules"] = [{**base, "id": phase, "phases": [phase]}
                                for phase in ("plan", "execution", "publication")]
        for checkpoint, phase in (
            ("planning", "plan"), ("pre-execution", "execution"), ("post-change", "execution"),
            ("pre-verification", "execution"), ("pre-publication", "publication"),
        ):
            with self.subTest(checkpoint=checkpoint):
                result = self.assess({phase: "clear"}, checkpoint=checkpoint)
                self.assertEqual([signal["ruleId"] for signal in result["signals"]], [phase])

    def test_filters_rules_by_checkpoint(self):
        self.policy["rules"].append({**self.policy["rules"][0], "id": "release", "phases": ["publication"]})
        result = self.assess({"release": "matched"}, checkpoint="pre-publication")
        self.assertEqual([signal["ruleId"] for signal in result["signals"]], ["release"])
        with self.assertRaisesRegex(RiskError, "not applicable"):
            self.assess({"release": "matched"})
        self.policy["rules"].pop()
        with self.assertRaisesRegex(RiskError, "no applicable"):
            self.assess({}, checkpoint="pre-publication")

    def test_rejects_duplicate_rules_and_invalid_context(self):
        previous = self.assess({"scope": "clear"}, epoch=2)
        for invalid in ({**previous, "changeId": "other"}, previous):
            with self.subTest(previous=invalid), self.assertRaises(RiskError):
                self.assess({"scope": "clear"}, previous=invalid)
        with self.assertRaises(RiskError):
            self.assess({"scope": "probably"})
        self.policy["rules"].append({**self.policy["rules"][0], "required": False})
        with self.assertRaisesRegex(RiskError, "duplicate rule"):
            self.assess({"scope": "clear"})
