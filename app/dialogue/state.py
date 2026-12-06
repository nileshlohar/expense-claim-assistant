"""Conversation state persistence (module M2; course L3/L5).

``SessionStore`` keeps ``DialogueState`` objects in memory and writes every change through to SQLite, so a
conversation survives a server restart and the Streamlit UI / CLI / API can resume the same session id.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from app.backend.claims_store import Database
from app.schemas import DialogueState


class SessionStore:
    def __init__(self, db: Database):
        self.db = db
        self._cache: dict[str, DialogueState] = {}

    def new(self, session_id: Optional[str] = None) -> DialogueState:
        return DialogueState(session_id=session_id or uuid.uuid4().hex[:12])

    def load(self, session_id: Optional[str]) -> Optional[DialogueState]:
        if not session_id:
            return None
        if session_id in self._cache:
            return self._cache[session_id]
        rows = self.db.query("SELECT state_json FROM sessions WHERE session_id=?", (session_id,))
        if not rows:
            return None
        state = DialogueState.model_validate_json(rows[0]["state_json"])
        self._cache[session_id] = state
        return state

    def save(self, state: DialogueState) -> None:
        self._cache[state.session_id] = state
        self.db.execute(
            "INSERT INTO sessions (session_id, state_json, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(session_id) DO UPDATE SET state_json=excluded.state_json, updated_at=excluded.updated_at",
            (state.session_id, state.model_dump_json(), datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )

    def delete(self, session_id: str) -> None:
        self._cache.pop(session_id, None)
        self.db.execute("DELETE FROM sessions WHERE session_id=?", (session_id,))
