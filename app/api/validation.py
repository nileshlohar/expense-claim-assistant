"""Request validation helpers (module M4). Basic input hygiene only - no safety filtering in Phase I."""
from __future__ import annotations

import re
import unicodedata

from app import config

EMPLOYEE_ID_RE = re.compile(r"^E\d{4}$", re.IGNORECASE)


def sanitize_message(text: str) -> str:
    """Strip control characters and surrounding whitespace; keep the user's wording otherwise."""
    cleaned = "".join(ch for ch in (text or "") if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    return cleaned.strip()


def message_problem(text: str) -> str | None:
    """Return a human-readable reason if the message cannot be processed, else None."""
    if len(text) > config.MAX_INPUT_CHARS:
        return f"Message too long ({len(text)} characters; limit {config.MAX_INPUT_CHARS})."
    return None


def valid_employee_id(value: str) -> bool:
    return bool(EMPLOYEE_ID_RE.match(value or ""))
