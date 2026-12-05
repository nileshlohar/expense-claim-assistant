from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator, Optional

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
CREATE INDEX IF NOT EXISTS idx_claims_employee ON claims (employee_id, id);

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


def _norm_id(claim_id: str) -> str:
    return claim_id.strip().upper()


class Database:
    """Thin shared SQLite wrapper (one connection, guarded by a lock; fine for a coursework-scale service)."""

    def __init__(self, path: str = ":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self.transaction() as conn:
            return conn.execute(sql, params)

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


class ClaimsStore:
    def __init__(self, db: Database):
        self.db = db

    def save_claim(self, claim: ClaimDraft, assessment: ClaimAssessment, status: str) -> str:
        """Insert a new claim atomically and return its generated id (C-000001, ...)."""
        now = _now()
        assessment_json = assessment.model_dump_json()

        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO claims (employee_id, status, claim_json, assessment_json, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?)",
                (claim.employee_id or "", status, "{}", assessment_json, now, now),
            )
            row_id = cur.lastrowid
            claim_id = f"C-{row_id:06d}"
            updated_claim = claim.model_copy(update={"claim_id": claim_id, "status": status})
            conn.execute(
                "UPDATE claims SET claim_id=?, claim_json=? WHERE id=?",
                (claim_id, updated_claim.model_dump_json(), row_id),
            )

        return claim_id

    def get_claim(self, claim_id: str) -> Optional[dict]:
        rows = self.db.query("SELECT * FROM claims WHERE claim_id=?", (_norm_id(claim_id),))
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
        norm_id = _norm_id(claim_id)
        updated_claim = claim.model_copy(update={"claim_id": norm_id, "status": status})
        self.db.execute(
            "UPDATE claims SET status=?, claim_json=?, assessment_json=?, updated_at=? WHERE claim_id=?",
            (status, updated_claim.model_dump_json(), assessment.model_dump_json(), _now(), norm_id),
        )

    def list_claims(self, employee_id: str) -> list[dict]:
        rows = self.db.query(
            "SELECT claim_id, status, created_at FROM claims WHERE employee_id=? ORDER BY id",
            (employee_id,),
        )
        return [dict(r) for r in rows]

    def past_items(self, employee_id: str, exclude_claim_id: Optional[str] = None) -> list[LineItem]:
        """Line items from the employee's *other* claims (used for duplicate detection, §1.4)."""
        if exclude_claim_id:
            rows = self.db.query(
                "SELECT claim_json FROM claims WHERE employee_id=? AND claim_id != ?",
                (employee_id, _norm_id(exclude_claim_id)),
            )
        else:
            rows = self.db.query(
                "SELECT claim_json FROM claims WHERE employee_id=?",
                (employee_id,),
            )

        items: list[LineItem] = []
        for r in rows:
            items.extend(ClaimDraft.model_validate_json(r["claim_json"]).items)
        return items

    # ---- employee_memory helpers -------------------------------------------------
    def set_memory(self, employee_id: str, key: str, value: str) -> None:
        self.db.execute(
            "INSERT INTO employee_memory (employee_id, key, value, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(employee_id, key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (employee_id, key, value, _now()),
        )

    def get_memory(self, employee_id: str, key: str) -> Optional[str]:
        rows = self.db.query(
            "SELECT value FROM employee_memory WHERE employee_id=? AND key=?",
            (employee_id, key),
        )
        return rows[0]["value"] if rows else None