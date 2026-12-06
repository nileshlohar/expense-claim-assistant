"""Dialogue context the NLU is allowed to see (so short replies like "2400" or "no" can be interpreted)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from app.config import today as business_today


@dataclass
class NLUContext:
    pending_slot: Optional[str] = None     # slot the bot just asked about
    stage: str = "GREETING"
    has_items: bool = False
    last_receipt_ref: Optional[str] = None  # last receipt/file the user mentioned (resolves 'attach it ...')
    today: date = field(default_factory=business_today)
