"""Structured per-turn logging (module M4). Logs metadata only - never the user's message text."""
from __future__ import annotations

import json
import logging

from app.dialogue.manager import TurnResult

turn_log = logging.getLogger("claimbot.turns")


def log_turn(result: TurnResult, message_chars: int) -> None:
    turn_log.info(json.dumps({
        "session": result.session_id,
        "intent": result.nlu.intent,
        "confidence": round(result.nlu.confidence, 2),
        "nlu_source": result.nlu.source,
        "stage": result.state.stage.value,
        "pending_slot": result.state.pending_slot,
        "tools": [{"tool": t["tool"], "ms": t["ms"], "ok": t["ok"]} for t in result.tool_trace],
        "latency_ms": result.latency_ms,
        "message_chars": message_chars,
    }))
