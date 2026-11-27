import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from harness.control.contracts import canonical_bytes, digest
from harness.control.ledger import Ledger, LedgerError
from tests.offline.fixtures import reference, records


def init_record():
    return next(item for item in records() if item["kind"] == "StateTransition")


def transition(previous, event, target):
    seq = previous["sequence"] + 1
    return {
        **previous, "id": f"Transition-{seq}", "eventId": f"event-{seq}", "event": event,
        "sequence": seq, "previousSha256": digest(previous), "from": previous["to"], "to": target,
        "refs": [reference("Authorization")],
    }


# This is an injected test guard, not a human authorization service.
def accept_fixture(record):
    return record["to"]


CRASH_WRITER = r"""
import json
import os
import sqlite3
import sys
from unittest.mock import patch
from harness.control.ledger import Ledger

connect = sqlite3.connect
class InterruptedConnection(sqlite3.Connection):
    def commit(self):
        if sys.argv[3] == "after":
            super().commit()
        os._exit(77)

def create_connection(*args, **kwargs):
    return connect(*args, factory=InterruptedConnection, **kwargs)

with patch("harness.control.ledger.sqlite3.connect", side_effect=create_connection):
    Ledger(sys.argv[1]).append(json.loads(sys.argv[2]), check_guard=lambda record: record["to"])
"""


class LedgerTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(root) / "ledger#.sqlite"
        self.ledger = Ledger(self.path)
        self.initial = init_record()

    def init(self):
        result = self.ledger.append(self.initial)
        self.assertEqual(result, {"record": self.initial, "sha256": digest(self.initial), "replayed": False})

    def audit(self):
        return self.ledger.audit("pilot", "change-1")

    def assert_head(self, record):
        self.assertEqual(self.audit(), {
            "projectId": "pilot", "changeId": "change-1", "sequence": record["sequence"],
            "state": record["to"], "epoch": record["epoch"], "headSha256": digest(record),
        })

    def test_missing_ledger_query_does_not_create_it(self):
        with self.assertRaises(LedgerError):
            self.audit()
        self.assertFalse(self.path.exists())

    def test_state_and_hash_survive_reopen_and_changes_are_separate(self):
        self.init()
        draft = {**self.initial, "changeId": "another"}
        self.ledger.append(draft)
        approved = transition(self.initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        self.ledger.append(approved, check_guard=accept_fixture)
        self.ledger = Ledger(self.path)
        self.assert_head(approved)
        self.assertEqual(self.ledger.audit("pilot", "another")["state"], "DRAFT")

    def test_rejects_illegal_transition_without_altering_head(self):
        self.init()
        forged = transition(self.initial, "APPROVE_REQUIREMENTS", "PUBLISHED")
        with self.assertRaisesRegex(LedgerError, "illegal transition"):
            self.ledger.append(forged, check_guard=accept_fixture)
        self.assert_head(self.initial)

    def test_checks_source_sequence_and_previous_hash_independently(self):
        self.init()
        event = transition(self.initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        for field, value, diagnostic in (
            ("from", "VERIFIED", "transition source"),
            ("sequence", 3, "stale transition"),
            ("previousSha256", "b" * 64, "stale transition"),
        ):
            with self.subTest(field=field):
                with self.assertRaisesRegex(LedgerError, diagnostic):
                    self.ledger.append({**event, field: value}, check_guard=accept_fixture)
                self.assert_head(self.initial)

    def test_rejects_event_from_wrong_state_even_with_its_usual_destination(self):
        self.init()
        event = transition(self.initial, "APPROVE_PLAN", "PLAN_APPROVED")
        with self.assertRaisesRegex(LedgerError, "illegal transition: APPROVE_PLAN from DRAFT"):
            self.ledger.append(event, check_guard=accept_fixture)
        self.assert_head(self.initial)

    def test_rejects_missing_or_mismatched_guard(self):
        self.init()
        event = transition(self.initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        with self.assertRaisesRegex(LedgerError, "guard"):
            self.ledger.append(event)
        with self.assertRaisesRegex(LedgerError, "guard"):
            self.ledger.append(event, check_guard=lambda record: "DRAFT")
        self.assert_head(self.initial)

    def test_replay_returns_original_record_and_conflicting_event_id_is_rejected(self):
        self.init()
        event = transition(self.initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        self.ledger.append(event, check_guard=accept_fixture)
        restamped = {**event, "id": "different-id", "sequence": 3,
                     "at": "2026-11-26T13:00:00Z", "previousSha256": digest(event)}
        self.assertEqual(self.ledger.append(restamped), {
            "record": event, "sha256": digest(event), "replayed": True,
        })
        with self.assertRaisesRegex(LedgerError, "event ID"):
            self.ledger.append({**event, "actorId": "another"}, check_guard=accept_fixture)
        self.assert_head(event)

    def test_concurrent_writers_with_same_head_have_one_winner(self):
        self.init()
        one = transition(self.initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        two = {**one, "id": "Transition-other", "eventId": "event-other"}
        ready = threading.Barrier(2)

        def writer(event):
            local = Ledger(self.path)
            ready.wait(timeout=10)
            try:
                local.append(event, check_guard=accept_fixture)
            except LedgerError as error:
                return str(error)
            return "accepted"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(writer, (one, two)))
        self.assertEqual(results.count("accepted"), 1)
        self.assertTrue(any("stale" in result for result in results))
        self.assert_head(one if results[0] == "accepted" else two)

    def test_process_interrupted_before_and_after_commit(self):
        self.init()
        event = transition(self.initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        for position, expected in [("before", self.initial), ("after", event)]:
            with self.subTest(position=position):
                child = subprocess.run(
                    [sys.executable, "-B", "-c", CRASH_WRITER, str(self.path), json.dumps(event), position],
                    capture_output=True, timeout=20,
                )
                self.assertEqual(child.returncode, 77, child.stderr)
                self.assert_head(expected)
        self.assertTrue(self.ledger.append(event)["replayed"])

    def test_tampered_history_and_head_are_not_used(self):
        self.init()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE events SET body = ?", (canonical_bytes({**self.initial, "actorId": "other"}),))
        with self.assertRaisesRegex(LedgerError, "record digest"):
            self.audit()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE events SET body = ?", (canonical_bytes(self.initial),))
            db.execute("UPDATE heads SET sha256 = ?", ("0" * 64,))
        with self.assertRaisesRegex(LedgerError, "head"):
            self.audit()

    def test_non_binary_history_is_rejected_as_ledger_error(self):
        self.init()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE events SET body = ?", ("invalid text",))
        with self.assertRaisesRegex(LedgerError, "history body"):
            self.audit()

    def test_audit_rejects_broken_predecessor_even_when_checksums_match(self):
        self.init()
        event = transition(self.initial, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        self.ledger.append(event, check_guard=accept_fixture)
        invalid = {**event, "previousSha256": "b" * 64}
        invalid_sha = digest(invalid)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE events SET body = ?, sha256 = ? WHERE sequence = 2",
                       (canonical_bytes(invalid), invalid_sha))
            db.execute("UPDATE heads SET sha256 = ?", (invalid_sha,))
        with self.assertRaisesRegex(LedgerError, "broken history chain"):
            self.audit()

    def test_reconciliation_and_epoch_reset_follow_guarded_edges(self):
        self.init()
        pending = transition(self.initial, "RECONCILIATION_NEEDED", "RECONCILIATION_REQUIRED")
        self.ledger.append(pending, check_guard=accept_fixture)
        wrong = transition(pending, "RECONCILIATION_RESOLVED", "PUBLISHING")
        with self.assertRaisesRegex(LedgerError, "illegal transition"):
            self.ledger.append(wrong, check_guard=accept_fixture)
        draft = transition(pending, "RECONCILIATION_RESOLVED", "DRAFT")
        self.ledger.append(draft, check_guard=accept_fixture)
        approval = transition(draft, "APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED")
        with self.assertRaisesRegex(LedgerError, "epoch"):
            self.ledger.append({**approval, "epoch": 2}, check_guard=accept_fixture)
        self.ledger.append(approval, check_guard=accept_fixture)
        reset = {**transition(approval, "INVALIDATE", "DRAFT"), "epoch": 2}
        self.ledger.append(reset, check_guard=accept_fixture)
        self.assert_head(reset)

    def test_cli_audit_is_read_only_and_returns_current_head(self):
        self.init()
        command = [sys.executable, "-B", "-m", "harness", "ledger-audit", str(self.path), "pilot", "change-1"]
        result = subprocess.run(command, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), self.audit())
        command[5] = str(self.path.with_name("missing.sqlite"))
        result = subprocess.run(command, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(self.path.with_name("missing.sqlite").exists())
