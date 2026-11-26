"""Transactional local storage for validated Control transitions."""
import sqlite3
from contextlib import closing
from pathlib import Path

from .contracts import ContractError, Contracts, canonical_bytes, parse_json

_FIXED = {
    "APPROVE_REQUIREMENTS": ("DRAFT", "REQUIREMENTS_APPROVED"),
    "APPROVE_PLAN": ("REQUIREMENTS_APPROVED", "PLAN_APPROVED"),
    "BEGIN_EXECUTION": ("PLAN_APPROVED", "EXECUTING"),
    "CHECKPOINT": ("EXECUTING", "EXECUTING"),
    "BEGIN_VERIFICATION": ("EXECUTING", "VERIFYING"),
    "VERIFICATION_PASSED": ("VERIFYING", "VERIFIED"),
    "VERIFICATION_FAILED": ("VERIFYING", "EXECUTING"),
    "BEGIN_PUBLICATION": ("VERIFIED", "PUBLISHING"),
    "PUBLICATION_CONFIRMED": ("PUBLISHING", "PUBLISHED"),
}
_ACTIVE = ("DRAFT", "REQUIREMENTS_APPROVED", "PLAN_APPROVED", "EXECUTING",
           "VERIFYING", "VERIFIED", "PUBLISHING")
_STAMPS = {"id", "sequence", "previousSha256", "at"}
_CREATE_EVENTS = """
CREATE TABLE IF NOT EXISTS events (
    project_id TEXT NOT NULL, change_id TEXT NOT NULL, sequence INTEGER NOT NULL,
    event_id TEXT NOT NULL, record_id TEXT NOT NULL, sha256 TEXT NOT NULL, body BLOB NOT NULL,
    PRIMARY KEY (project_id, change_id, sequence),
    UNIQUE (project_id, change_id, event_id),
    UNIQUE (project_id, change_id, record_id)
)
"""
_CREATE_HEADS = """
CREATE TABLE IF NOT EXISTS heads (
    project_id TEXT NOT NULL, change_id TEXT NOT NULL, sequence INTEGER NOT NULL, sha256 TEXT NOT NULL,
    PRIMARY KEY (project_id, change_id)
)
"""


class LedgerError(ContractError):
    """The transition or persisted history cannot be accepted."""


def _check_link(previous, previous_sha, record):
    event, before, after = record["event"], record["from"], record["to"]
    if previous is None:
        if event != "INIT":
            raise LedgerError("first transition must be INIT")
        return
    if record["sequence"] != previous["sequence"] + 1 or record["previousSha256"] != previous_sha:
        raise LedgerError("stale transition or broken history chain")
    if before != previous["to"]:
        raise LedgerError("transition source differs from current state")
    if event in _FIXED:
        allowed = (before, after) == _FIXED[event]
    elif event == "RECONCILIATION_NEEDED":
        allowed = before in _ACTIVE and after == "RECONCILIATION_REQUIRED"
    elif event == "RECONCILIATION_RESOLVED":
        allowed = before == "RECONCILIATION_REQUIRED" and after in (*_ACTIVE[:-1], "PUBLISHED")
    elif event in ("INVALIDATE", "REVOKE_AUTHORIZATION"):
        allowed = (
            before in _ACTIVE
            and after in _ACTIVE[:-1]
            and _ACTIVE.index(after) <= _ACTIVE.index(before)
        )
    else:
        allowed = False
    if not allowed:
        raise LedgerError(f"illegal transition: {event} from {before} to {after}")

    old_epoch = previous["epoch"]
    if record["epoch"] != old_epoch and not (
        event == "INVALIDATE" and after == "DRAFT" and record["epoch"] == old_epoch + 1
    ):
        raise LedgerError("epoch can only advance by one on invalidation back to DRAFT")


def _request_bytes(record):
    return canonical_bytes({key: value for key, value in record.items() if key not in _STAMPS})


class Ledger:
    """Persist transitions after checks supplied by trusted Control code.

    A guard later supplied by Control must verify evidence and authorization
    and return the destination it derives. The store does not authorize actions.
    """

    def __init__(self, database, *, contracts=None):
        self.path = Path(database).absolute()
        self.contracts = contracts if contracts is not None else Contracts()

    def _validate(self, record):
        sha = self.contracts.validate(record)
        if record["kind"] != "StateTransition":
            raise LedgerError("expected a StateTransition")
        return sha

    def _history(self, db, key):
        last = head_sha = None
        by_event = {}
        rows = db.execute(
            "SELECT sequence, event_id, record_id, sha256, body FROM events "
            "WHERE project_id = ? AND change_id = ? ORDER BY sequence", key,
        )
        for seq, event_id, record_id, sha, body in rows:
            if not isinstance(body, bytes):
                raise LedgerError(f"non-binary history body at sequence {seq}")
            try:
                record = parse_json(body)
            except ContractError as error:
                raise LedgerError(f"invalid history body at sequence {seq}") from error
            if self._validate(record) != sha:
                raise LedgerError(f"record digest mismatch at sequence {seq}")
            if (record["projectId"], record["changeId"], record["sequence"],
                record["eventId"], record["id"]) != (*key, seq, event_id, record_id):
                raise LedgerError(f"record index mismatch at sequence {seq}")
            if canonical_bytes(record) != body:
                raise LedgerError(f"non-canonical history body at sequence {seq}")
            _check_link(last, head_sha, record)
            last, head_sha = record, sha
            by_event[event_id] = (record, sha)

        actual = db.execute(
            "SELECT sequence, sha256 FROM heads WHERE project_id = ? AND change_id = ?", key,
        ).fetchone()
        expected = (last["sequence"], head_sha) if last else None
        if actual != expected:
            raise LedgerError("head does not match confirmed history")
        return last, head_sha, by_event

    def append(self, record, *, check_guard=None):
        """Append atomically. Replay ignores server-generated envelope stamps."""
        sha = self._validate(record)
        body = canonical_bytes(record)
        record = parse_json(body)
        key = record["projectId"], record["changeId"]
        try:
            with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                db.execute(_CREATE_EVENTS)
                db.execute(_CREATE_HEADS)
                last, head_sha, events = self._history(db, key)
                if stored := events.get(record["eventId"]):
                    original, original_sha = stored
                    if _request_bytes(original) != _request_bytes(record):
                        raise LedgerError("event ID already used for a different request")
                    return {"record": original, "sha256": original_sha, "replayed": True}

                _check_link(last, head_sha, record)
                if record["event"] != "INIT" and (
                    check_guard is None or check_guard(parse_json(body)) != record["to"]
                ):
                    raise LedgerError("transition guard did not authorize the destination")
                db.execute(
                    "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (*key, record["sequence"], record["eventId"], record["id"], sha, body),
                )
                db.execute(
                    "INSERT INTO heads VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(project_id, change_id) DO UPDATE SET "
                    "sequence = excluded.sequence, sha256 = excluded.sha256",
                    (*key, record["sequence"], sha),
                )
                db.commit()
        except sqlite3.Error as error:
            raise LedgerError(f"cannot append transition: {error}") from error
        return {"record": record, "sha256": sha, "replayed": False}

    def audit(self, project_id, change_id):
        """Read and validate one stream without creating or updating the store."""
        try:
            with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, isolation_level=None)) as db:
                db.execute("BEGIN")
                head, head_sha, _ = self._history(db, (project_id, change_id))
        except sqlite3.Error as error:
            raise LedgerError(f"cannot read ledger: {error}") from error
        return {
            "projectId": project_id, "changeId": change_id, "sequence": head["sequence"] if head else 0,
            "state": head["to"] if head else None, "epoch": head["epoch"] if head else None,
            "headSha256": head_sha,
        }
