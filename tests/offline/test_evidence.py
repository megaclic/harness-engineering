import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from harness.control.evidence import EvidenceCollector, EvidenceError, CommandResult
from harness.control.contracts import digest
from tests.offline.fixtures import records, reference


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(root) / "evidence.db"
        self.collector = EvidenceCollector(self.path)
        fixtures = {r["kind"]: r for r in records()}
        self.candidate = fixtures["ProjectSnapshot"]
        self.command = fixtures["Policy"]["commandCatalog"][0]
        self.inputs = [reference(kind) for kind in ("Plan", "Authorization", "Toolchain", "ScopedPolicy", "CommandLog")]
        for index, item in enumerate(self.inputs, start=1):
            item["sha256"] = f"{index:064x}"
        self.arguments = dict(attempt_id="attempt-1", project_id="pilot", change_id="change-1",
                              producer_id="collector", command=self.command, inputs=self.inputs,
                              catalogue=[self.command], snapshot=lambda: self.candidate, authorize=lambda _: True)

    def collect(self, result=None, **updates):
        return self.collector.collect(**(self.arguments | {
            "backend": lambda _: result or CommandResult("exited", 0, b"", b""),
        } | updates))[0]

    def green(self, record, **updates):
        return self.collector.require_green(record, **(dict(
            candidate=self.candidate, expected_inputs=self.inputs, command=self.command,
            require_valid=lambda _: None) | updates))

    def test_empty_captured_streams_are_green_with_exact_context(self):
        record = self.collect()
        self.assertEqual(record["stdoutSha256"], "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        self.assertEqual(self.green(record), digest(record))
        self.assertEqual(record["before"], record["after"])
        self.assertEqual(record["inputs"], self.inputs)

    def test_incomplete_or_nonzero_results_fail_closed(self):
        for index, result in enumerate((
            CommandResult("timeout", None, b"partial", b""),
            CommandResult("capture-failed", 0, None, b""),
            CommandResult("exited", 1, b"bad", b"error"),
        )):
            record = self.collect(result, attempt_id=f"attempt-{index}")
            with self.assertRaisesRegex(EvidenceError, "incomplete or not green"):
                self.green(record)

    def test_other_candidate_command_inputs_and_forged_result_are_rejected(self):
        record = self.collect()
        for update in (
            {"candidate": {**self.candidate, "headCommit": "c"*40}},
            {"command": {**self.command, "timeoutMs": 2}},
            {"expected_inputs": self.inputs[:-1]},
        ):
            with self.subTest(update=update), self.assertRaises(EvidenceError):
                self.green(record, **update)
        with self.assertRaisesRegex(EvidenceError, "stored captured"):
            self.green({**record, "producerId": "agent"})

    def test_invalidation_is_checked_at_use(self):
        record = self.collect()
        def invalid(sha):
            raise EvidenceError("invalid dependency")
        with self.assertRaisesRegex(EvidenceError, "invalid dependency"):
            self.green(record, require_valid=invalid)

    def test_all_inputs_and_candidate_are_checked_for_invalidation(self):
        record = self.collect()
        for expected in [*self.inputs, record["before"]]:
            def check(sha):
                if sha == expected["sha256"]:
                    raise EvidenceError("invalid dependency")
            with self.assertRaisesRegex(EvidenceError, "invalid dependency"):
                self.green(record, require_valid=check)

    def test_snapshot_change_during_backend_is_not_hidden_by_shared_dict(self):
        def backend(command):
            self.candidate["headCommit"] = "c" * 40
            return CommandResult("exited", 0, b"", b"")
        record = self.collect(backend=backend)
        self.assertNotEqual(record["before"], record["after"])
        with self.assertRaisesRegex(EvidenceError, "another candidate"):
            self.green(record)

    def test_non_catalogue_command_never_runs_backend(self):
        calls = []
        with self.assertRaisesRegex(EvidenceError, "catalogue"):
            self.collect(catalogue=[], backend=lambda _: calls.append(True))
        self.assertEqual(calls, [])

    def test_only_after_snapshot_changed_also_blocks_proof(self):
        snapshots = iter([self.candidate, {**self.candidate, "headCommit": "d"*40}])
        record = self.collect(snapshot=lambda: next(snapshots))
        with self.assertRaisesRegex(EvidenceError, "another candidate"):
            self.green(record)

    def test_stderr_integrity_is_checked_independently(self):
        record = self.collect()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE attempts SET stderr = ?", (b"tampered stderr",))
        with self.assertRaisesRegex(EvidenceError, "digest"):
            self.green(record)

    def test_authorization_denial_and_repeat_attempt_never_run_backend(self):
        calls = []
        backend = lambda _: calls.append(True) or CommandResult("exited", 0, b"", b"")
        with self.assertRaisesRegex(EvidenceError, "denied"):
            self.collect(backend=backend, authorize=lambda _: False)
        with self.assertRaisesRegex(EvidenceError, "already used"):
            self.collect(backend=backend)
        self.assertEqual(calls, [])

    def test_tampered_stored_stream_fails_digest_check(self):
        record = self.collect()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE attempts SET stdout = ?", (b"tampered",))
        with self.assertRaisesRegex(EvidenceError, "digest"):
            self.green(record)
