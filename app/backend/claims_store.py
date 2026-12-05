"""SQLite-backed mock claims store + long-term employee memory table (module M3).

Everything here is synthetic: "submitting" a claim just inserts a row. No payment is ever made.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Optional

from app.schemas import ClaimAssessment, ClaimDraft, LineItem

_SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT UNIQUE,
    employee_id TEXT NOT NULL,
    status TEXT NOT NULL,
    claim_json TEXT NOT NULL,
    assessment_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS employee_memory (
    employee_id TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (employee_id, key)
);
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    state_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """Thin shared SQLite wrapper (one connection, guarded by a lock; fine for a coursework-scale service)."""

    def __init__(self, path: str = ":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()


class ClaimsStore:
    def __init__(self, db: Database):
        self.db = db

    def save_claim(self, claim: ClaimDraft, assessment: ClaimAssessment, status: str) -> str:
        """Insert a new claim and return its generated id (C-000001, ...)."""
        now = _now()
        cur = self.db.execute(
            "INSERT INTO claims (employee_id, status, claim_json, assessment_json, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?)",
            (claim.employee_id or "", status, "{}", None, now, now),
        )
        claim_id = f"C-{cur.lastrowid:06d}"
        claim = claim.model_copy(update={"claim_id": claim_id, "status": status})
        self.db.execute(
            "UPDATE claims SET claim_id=?, claim_json=?, assessment_json=? WHERE id=?",
            (claim_id, claim.model_dump_json(), assessment.model_dump_json(), cur.lastrowid),
        )
        return claim_id

    def get_claim(self, claim_id: str) -> Optional[dict]:
        rows = self.db.query("SELECT * FROM claims WHERE claim_id=?", (claim_id.upper(),))
        if not rows:
            return None
        r = rows[0]
        return {
            "claim_id": r["claim_id"],
            "employee_id": r["employee_id"],
            "status": r["status"],
            "claim": ClaimDraft.model_validate_json(r["claim_json"]),
            "assessment": ClaimAssessment.model_validate_json(r["assessment_json"]) if r["assessment_json"] else None,
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def update_claim(self, claim_id: str, claim: ClaimDraft, assessment: ClaimAssessment, status: str) -> None:
        claim = claim.model_copy(update={"claim_id": claim_id, "status": status})
        self.db.execute(
            "UPDATE claims SET status=?, claim_json=?, assessment_json=?, updated_at=? WHERE claim_id=?",
            (status, claim.model_dump_json(), assessment.model_dump_json(), _now(), claim_id),
        )

    def list_claims(self, employee_id: str) -> list[dict]:
        rows = self.db.query("SELECT claim_id, status, created_at FROM claims WHERE employee_id=? ORDER BY id", (employee_id,))
        return [dict(r) for r in rows]

    def past_items(self, employee_id: str, exclude_claim_id: Optional[str] = None) -> list[LineItem]:
        """Line items from the employee's *other* claims (used for duplicate detection, §1.4)."""
        items: list[LineItem] = []
        for r in self.db.query("SELECT claim_json FROM claims WHERE employee_id=? AND claim_id IS NOT ?",
                               (employee_id, exclude_claim_id)):
            items.extend(ClaimDraft.model_validate_json(r["claim_json"]).items)
        return items
