"""Shared data models (pydantic v2): claim data, policy results, dialogue state and API payloads."""
from __future__ import annotations

from datetime import date as Date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- claim data
class LineItem(BaseModel):
    """One expense line. Every field starts empty and is filled turn by turn."""

    category: Optional[str] = None            # key of categories.yaml, e.g. "taxi"
    amount: Optional[float] = None            # in `currency`
    currency: str = "INR"
    date: Optional[Date] = None
    merchant: Optional[str] = None
    nights: Optional[int] = None              # lodging only
    attendees: list[str] = Field(default_factory=list)   # client entertainment only
    pre_approval_id: Optional[str] = None     # "NONE" == user says they have none
    receipt_ref: Optional[str] = None         # "NONE" == user says they have no receipt
    flags: list[str] = Field(default_factory=list)       # e.g. ["alcohol"]


class ClaimDraft(BaseModel):
    claim_id: Optional[str] = None            # assigned on submit
    employee_id: Optional[str] = None
    purpose: Optional[str] = None             # claim-level business purpose (§1.5)
    items: list[LineItem] = Field(default_factory=list)
    status: Optional[str] = None              # SUBMITTED | PENDING_DOCS


# --------------------------------------------------------------------------- policy results
class Issue(BaseModel):
    code: str                                 # e.g. OVER_CAP, EXPIRED, ALCOHOL
    message: str
    section: str                              # policy clause, e.g. "3.2"


class MissingDoc(BaseModel):
    code: str                                 # receipt | attendees | pre_approval | purpose
    name: str
    section: str


class ItemStatus(str, Enum):
    OK = "OK"                                 # fully reimbursable, nothing missing
    CAPPED = "CAPPED"                         # reimbursable up to the policy cap
    NEEDS_DOCS = "NEEDS_DOCS"                 # reimbursable once documents are attached
    REJECTED = "REJECTED"                     # not reimbursable under the policy


class ItemAssessment(BaseModel):
    index: int
    category: Optional[str] = None
    status: ItemStatus
    claimed_inr: float = 0.0
    reimbursable_inr: float = 0.0
    fx_rate: Optional[float] = None
    fx_rate_date: Optional[Date] = None
    issues: list[Issue] = Field(default_factory=list)
    missing_docs: list[MissingDoc] = Field(default_factory=list)


class ClaimAssessment(BaseModel):
    items: list[ItemAssessment] = Field(default_factory=list)
    total_claimed_inr: float = 0.0
    total_reimbursable_inr: float = 0.0
    approval_tier: Optional[str] = None
    approval_section: Optional[str] = None
    claim_missing_docs: list[MissingDoc] = Field(default_factory=list)   # claim-level, e.g. business purpose
    missing_docs_count: int = 0
    status: str = "READY"                     # READY | PENDING_DOCS | NOT_REIMBURSABLE | EMPTY


# --------------------------------------------------------------------------- dialogue state
class Stage(str, Enum):
    GREETING = "GREETING"
    COLLECTING = "COLLECTING"
    CONFIRMING = "CONFIRMING"
    SUBMITTED = "SUBMITTED"
    PENDING_DOCS = "PENDING_DOCS"


class Turn(BaseModel):
    role: str                                 # "user" | "bot"
    text: str


class DialogueState(BaseModel):
    session_id: str
    employee_id: Optional[str] = None
    stage: Stage = Stage.GREETING
    claim: ClaimDraft = Field(default_factory=ClaimDraft)
    active_item_idx: Optional[int] = None     # item the user is "talking about" (coreference: "it")
    pending_slot: Optional[str] = None        # field the bot just asked for
    retry_counts: dict[str, int] = Field(default_factory=dict)
    turns: list[Turn] = Field(default_factory=list)
    last_assessment: Optional[ClaimAssessment] = None
    last_claim_id: Optional[str] = None       # most recent submitted claim (for status / attach-receipt)
    last_receipt_ref: Optional[str] = None    # last file/receipt the user mentioned (so 'attach it to item 1' works)


# --------------------------------------------------------------------------- NLU output
class NLUResult(BaseModel):
    intent: str
    confidence: float = 1.0
    slots: dict[str, Any] = Field(default_factory=dict)
    source: str = "rules"                     # rules | rules+llm
    errors: list[str] = Field(default_factory=list)   # extraction problems, e.g. "amount_not_positive"


# --------------------------------------------------------------------------- API payloads
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    employee_id: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    stage: str
    intent: str
    pending_slot: Optional[str] = None
    claim: dict[str, Any] = Field(default_factory=dict)
    assessment: Optional[dict[str, Any]] = None
    citations: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
