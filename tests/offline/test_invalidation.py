import tempfile
import unittest
from pathlib import Path

from harness.control.invalidation import ValidityStore, InvalidationError
from tests.offline.fixtures import records


class InvalidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.temp) / "validity.sqlite"
        self.store = ValidityStore(self.path)
        self.fixture = {r["kind"]: r for r in records()}

    def test_propagates_to_dependents_and_returns_earliest_stage(self):
        root = self.store.register(self.fixture["Requirement"], stage="DRAFT")
        plan = self.store.register(self.fixture["Plan"], [root], stage="REQUIREMENTS_APPROVED")
        auth = self.store.register(self.fixture["Authorization"], [plan], stage="PLAN_APPROVED")
        result = self.store.invalidate(root)
        self.assertEqual(result, {"invalidated": sorted([root, plan, auth]), "returnTo": "DRAFT"})
        for sha in (root, plan, auth):
            with self.assertRaises(InvalidationError):
                self.store.require_valid(sha)

    def test_destination_change_preserves_independent_proof(self):
        proof = self.store.register(self.fixture["Evidence"], stage="EXECUTING")
        release = self.store.register(self.fixture["ReleaseManifest"], [proof], stage="VERIFIED")
        result = self.store.invalidate(release)
        self.assertEqual(result, {"invalidated": [release], "returnTo": "VERIFIED"})
        self.assertEqual(self.store.require_valid(proof), self.fixture["Evidence"])

    def test_restore_or_restart_never_reactivates_revoked_content(self):
        auth = self.store.register(self.fixture["Authorization"], stage="PLAN_APPROVED")
        self.store.invalidate(auth)
        reopened = ValidityStore(self.path)
        with self.assertRaises(InvalidationError):
            reopened.register(self.fixture["Authorization"], stage="PLAN_APPROVED")
        with self.assertRaises(InvalidationError):
            reopened.require_valid(auth)
        fresh = {**self.fixture["Authorization"], "id": "fresh-approval"}
        new_sha = reopened.register(fresh, stage="PLAN_APPROVED")
        self.assertEqual(reopened.require_valid(new_sha), fresh)

    def test_identical_content_is_idempotent_and_graph_cannot_be_rewritten(self):
        root = self.store.register(self.fixture["Requirement"], stage="DRAFT")
        self.assertEqual(self.store.register(self.fixture["Requirement"], stage="DRAFT"), root)
        with self.assertRaises(InvalidationError):
            self.store.register(self.fixture["Requirement"], stage="VERIFIED")
        other = {**self.fixture["Plan"], "projectId": "another"}
        with self.assertRaisesRegex(InvalidationError, "scope"):
            self.store.register(other, [root], stage="REQUIREMENTS_APPROVED")
        with self.assertRaises(InvalidationError):
            self.store.register(self.fixture["Plan"], ["0"*64], stage="REQUIREMENTS_APPROVED")
