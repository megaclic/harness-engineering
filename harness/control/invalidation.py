"""Durable dependency invalidation for versioned Control artifacts."""
import sqlite3
from contextlib import closing
from pathlib import Path

from .contracts import ContractError, Contracts, canonical_bytes, parse_json, digest

_STAGES = ("DRAFT", "REQUIREMENTS_APPROVED", "PLAN_APPROVED", "EXECUTING", "VERIFYING", "VERIFIED")


class InvalidationError(ContractError):
    """A dependency is missing, invalid, or inconsistent."""


class ValidityStore:
    """Control-owned local dependency graph with permanent invalidation tombstones."""

    def __init__(self, path, *, contracts=None):
        self.path = Path(path)
        self.contracts = contracts or Contracts()
        with closing(self._connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS artifacts (
                    sha TEXT PRIMARY KEY, body BLOB NOT NULL, stage TEXT NOT NULL,
                    invalid INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS dependencies (
                    consumer TEXT NOT NULL, source TEXT NOT NULL,
                    PRIMARY KEY (consumer, source));
            """)

    def _connect(self):
        return sqlite3.connect(self.path)

    def register(self, record, dependencies=(), *, stage):
        sha = self.contracts.validate(record)
        if stage not in _STAGES:
            raise InvalidationError("invalid recovery stage")
        dependencies = sorted(set(dependencies))
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT body, stage, invalid FROM artifacts WHERE sha = ?", (sha,)).fetchone()
            if existing:
                old_deps = [row[0] for row in db.execute(
                    "SELECT source FROM dependencies WHERE consumer = ? ORDER BY source", (sha,))]
                if existing[2] or existing[1] != stage or old_deps != dependencies:
                    raise InvalidationError("artifact is invalid or registered with different dependencies")
                return sha
            for source in dependencies:
                row = db.execute("SELECT body, invalid FROM artifacts WHERE sha = ?", (source,)).fetchone()
                if not row or row[1]:
                    raise InvalidationError("missing or invalid dependency")
                parent = parse_json(row[0])
                if (parent["projectId"], parent["changeId"]) != (record["projectId"], record["changeId"]):
                    raise InvalidationError("dependency scope mismatch")
            db.execute("INSERT INTO artifacts(sha, body, stage) VALUES (?, ?, ?)",
                       (sha, canonical_bytes(record), stage))
            db.executemany("INSERT INTO dependencies VALUES (?, ?)", [(sha, source) for source in dependencies])
        return sha

    def invalidate(self, source):
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM artifacts WHERE sha = ?", (source,)).fetchone():
                raise InvalidationError("unknown invalidation source")
            rows = db.execute("""
                WITH RECURSIVE affected(sha) AS (
                    SELECT ? UNION SELECT d.consumer FROM dependencies d JOIN affected a ON d.source = a.sha
                ) SELECT sha, stage FROM artifacts WHERE sha IN affected ORDER BY sha
            """, (source,)).fetchall()
            db.executemany("UPDATE artifacts SET invalid = 1 WHERE sha = ?", [(row[0],) for row in rows])
        return {"invalidated": [row[0] for row in rows],
                "returnTo": min((row[1] for row in rows), key=_STAGES.index)}

    def require_valid(self, sha):
        with closing(self._connect()) as db:
            row = db.execute("SELECT body, invalid FROM artifacts WHERE sha = ?", (sha,)).fetchone()
        if not row or row[1]:
            raise InvalidationError("artifact is missing or invalid")
        record = parse_json(row[0])
        if digest(record) != sha:
            raise InvalidationError("artifact digest mismatch")
        return record
