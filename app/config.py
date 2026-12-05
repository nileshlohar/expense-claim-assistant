"""Central configuration: environment variables, paths and the (pinnable) clock."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "backend" / "data"


def _load_dotenv() -> None:
    """Tiny .env loader (avoids another dependency). Real env vars win."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


def env(name: str, default: str = "") -> str:
    val = os.environ.get(name)
    return val if val not in (None, "") else default


def llm_backend() -> str:
    return env("LLM_BACKEND", "none").lower()


def db_path() -> str:
    return env("CLAIMBOT_DB", str(ROOT / "claimbot.db"))


def today() -> date:
    """Business 'today'. Pin with CLAIMBOT_TODAY=YYYY-MM-DD for reproducible runs."""
    pinned = env("CLAIMBOT_TODAY")
    return date.fromisoformat(pinned) if pinned else date.today()


# Dialogue tuning knobs
MAX_RETRIES_PER_SLOT = 3
MAX_INPUT_CHARS = 1000
INTENT_CONFIDENCE_THRESHOLD = 0.6  # below this the NLU may consult the LLM
SHORT_TERM_WINDOW = 6              # turns kept in short-term memory
SUBMISSION_WINDOW_DAYS = 30
