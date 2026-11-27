"""Capture trusted backend results in an immutable local evidence store."""
import hashlib
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .contracts import Contracts, ContractError, canonical_bytes, parse_json, digest


class EvidenceError(ContractError):
    """A captured attempt cannot satisfy its required proof."""


@dataclass(frozen=True)
class CommandResult:
    termination: str
    exit_code: int | None
    stdout: bytes | None
    stderr: bytes | None


def _hash(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _ref(record):
    return {"kind": record["kind"], "id": record["id"], "sha256": digest(record)}


def _now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class EvidenceCollector:
    """Control supplies the catalogue, backend, snapshot reader and fresh authorization guard."""

    def __init__(self, database, *, contracts=None):
        self.path = Path(database)
        self.contracts = contracts or Contracts()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS attempts (
                id TEXT PRIMARY KEY, evidence BLOB, stdout BLOB, stderr BLOB)""")

    def collect(self, *, attempt_id, project_id, change_id, producer_id, command, inputs,
                catalogue, backend, snapshot, authorize):
        if command not in catalogue:
            raise EvidenceError("command is not in the approved catalogue")
        command = parse_json(canonical_bytes(command))
        inputs = parse_json(canonical_bytes(inputs))
        if {item["kind"] for item in inputs} != {"Plan", "Authorization", "Toolchain", "ScopedPolicy", "CommandLog"}:
            raise EvidenceError("command inputs must bind plan, authorization, toolchain, policy and log")
        # Reserve before any effect. An incomplete reservation remains inconclusive.
        with closing(sqlite3.connect(self.path)) as db, db:
            try:
                db.execute("INSERT INTO attempts(id) VALUES (?)", (attempt_id,))
            except sqlite3.IntegrityError as error:
                raise EvidenceError("attempt ID already used; reconcile before retrying") from error
        before = parse_json(canonical_bytes(snapshot()))
        self.contracts.validate(before)
        if before["kind"] != "ProjectSnapshot" or (before["projectId"], before["changeId"]) != (project_id, change_id):
            raise EvidenceError("snapshot scope mismatch")
        self.contracts.validate(dict(
            kind="Evidence", schemaVersion="0.1.0", id=attempt_id, attemptId=attempt_id,
            projectId=project_id, changeId=change_id, producerId=producer_id, type="command",
            startedAt=_now(), finishedAt=_now(), inputs=inputs, command=command,
            termination="capture-failed", exitCode=None, stdoutSha256=None, stderrSha256=None,
            before=_ref(before), after=None,
        ))
        if authorize(command) is not True:
            raise EvidenceError("command authorization denied")
        started = _now()
        result = backend(parse_json(canonical_bytes(command)))
        if not isinstance(result, CommandResult):
            raise EvidenceError("backend did not return a captured command result")
        after = parse_json(canonical_bytes(snapshot()))
        self.contracts.validate(after)
        if after["kind"] != "ProjectSnapshot" or (after["projectId"], after["changeId"]) != (project_id, change_id):
            raise EvidenceError("snapshot scope mismatch")
        for stream in (result.stdout, result.stderr):
            if stream is not None and not isinstance(stream, bytes):
                raise EvidenceError("backend stream is not bytes")
        record = dict(
            kind="Evidence", schemaVersion="0.1.0", id=attempt_id, attemptId=attempt_id,
            projectId=project_id, changeId=change_id, producerId=producer_id, type="command",
            startedAt=started, finishedAt=_now(), inputs=inputs, command=command,
            termination=result.termination, exitCode=result.exit_code,
            stdoutSha256=_hash(result.stdout), stderrSha256=_hash(result.stderr),
            before=_ref(before), after=_ref(after),
        )
        sha = self.contracts.validate(record)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE attempts SET evidence = ?, stdout = ?, stderr = ? WHERE id = ?",
                       (canonical_bytes(record), result.stdout, result.stderr, attempt_id))
        return record, sha

    def require_green(self, record, *, candidate, expected_inputs, command, require_valid):
        """Check stored provenance and current dependencies before using a captured result."""
        sha = self.contracts.validate(record)
        self.contracts.validate(candidate)
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT evidence, stdout, stderr FROM attempts WHERE id = ?",
                             (record["attemptId"],)).fetchone()
        if not row or row[0] != canonical_bytes(record):
            raise EvidenceError("evidence is not the stored captured result")
        if (record["termination"] != "exited" or record["exitCode"] != 0
                or row[1] is None or row[2] is None):
            raise EvidenceError("command result is incomplete or not green")
        if (_hash(row[1]), _hash(row[2])) != (record["stdoutSha256"], record["stderrSha256"]):
            raise EvidenceError("captured stream digest mismatch")
        if (record["before"] != _ref(candidate) or record["after"] != _ref(candidate)
                or record["command"] != command):
            raise EvidenceError("proof belongs to another candidate or command")
        if {canonical_bytes(item) for item in record["inputs"]} != {
                canonical_bytes(item) for item in expected_inputs}:
            raise EvidenceError("proof inputs differ from the required context")
        for item in [*expected_inputs, record["before"], record["after"]]:
            require_valid(item["sha256"])
        return sha
