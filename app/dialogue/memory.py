"""Memory mechanisms (module M2; course L5).

* Short-term (working) memory: the last N turns of the current session, used for LLM context and UI display.
* Long-term (semantic/episodic) memory: per-employee facts that persist across sessions in SQLite
  (last claim, number of claims filed, last category), used for personalised greetings.

Only synthetic employee IDs are stored - never free-text conversation content.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app import config
from app.backend.claims_store import Database
from app.schemas import DialogueState, Turn


class ShortTermMemory:
    def __init__(self, window: int = config.SHORT_TERM_WINDOW):
        self.window = window

    def add(self, state: DialogueState, role: str, text: str) -> None:
        state.turns.append(Turn(role=role, text=text))
        if len(state.turns) > 200:                 # hard cap on stored history
            del state.turns[: len(state.turns) - 200]

    def recent(self, state: DialogueState) -> list[Turn]:
        return state.turns[-2 * self.window:]


class LongTermMemory:
    def __init__(self, db: Database):
        self.db = db

    def remember(self, employee_id: str, key: str, value: str) -> None:
        self.db.execute(
            "INSERT INTO employee_memory (employee_id, key, value, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(employee_id, key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (employee_id, key, value, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )

    def recall(self, employee_id: str, key: str, default: Optional[str] = None) -> Optional[str]:
        rows = self.db.query("SELECT value FROM employee_memory WHERE employee_id=? AND key=?", (employee_id, key))
        return rows[0]["value"] if rows else default

    def profile(self, employee_id: str) -> dict[str, str]:
        rows = self.db.query("SELECT key, value FROM employee_memory WHERE employee_id=?", (employee_id,))
        return {r["key"]: r["value"] for r in rows}

    def record_submission(self, employee_id: str, claim_id: str, status: str, categories: list[str]) -> None:
        self.remember(employee_id, "last_claim_id", claim_id)
        self.remember(employee_id, "last_claim_status", status)
        self.remember(employee_id, "claims_filed", str(int(self.recall(employee_id, "claims_filed", "0")) + 1))
        if categories:
            self.remember(employee_id, "last_category", categories[0])

    def forget(self, employee_id: str) -> None:
        """Privacy control: erase everything remembered about an employee."""
        self.db.execute("DELETE FROM employee_memory WHERE employee_id=?", (employee_id,))
