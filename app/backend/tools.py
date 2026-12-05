"""Tool layer (module M3; course L4): typed Python tools + JSON schemas + a dispatcher.

The dialogue manager calls these tools; ``TOOL_SCHEMAS`` is the function-calling contract that an
LLM-driven agent (Phase II) could use unchanged. Every call is recorded in ``registry.trace`` so each
turn's tool usage can be logged and shown in transcripts.
"""
from __future__ import annotations

import json
import re
import time
from datetime import date
from typing import Any, Optional

from app.backend.claims_store import ClaimsStore, Database
from app.backend.fx import FxTable, NoRateAvailable, UnsupportedCurrency
from app.backend.policy_engine import PolicyEngine
from app.backend.policy_rag import PolicyIndex
from app.config import DATA_DIR
from app.schemas import ClaimAssessment, ClaimDraft

RECEIPT_RE = re.compile(r"^(R(?:-\d+|\d{2,})|[\w\-]+\.(pdf|png|jpe?g))$", re.IGNORECASE)

TOOL_SCHEMAS = [
    {"name": "lookup_employee", "description": "Fetch an employee profile (name, grade, cost centre) by employee ID such as E1001.",
     "parameters": {"type": "object", "properties": {"employee_id": {"type": "string"}}, "required": ["employee_id"]}},
    {"name": "convert_currency", "description": "Convert an amount to INR using the dated sample FX rate on/before the date.",
     "parameters": {"type": "object", "properties": {"amount": {"type": "number"}, "currency": {"type": "string"},
                                                     "on_date": {"type": "string", "format": "date"}},
                    "required": ["amount", "currency", "on_date"]}},
    {"name": "check_policy", "description": "Apply the expense policy to a claim draft and return per-item status, caps, issues and missing documents.",
     "parameters": {"type": "object", "properties": {"claim": {"type": "object"}, "employee_id": {"type": "string"}},
                    "required": ["claim", "employee_id"]}},
    {"name": "search_policy", "description": "Retrieve the most relevant policy clauses (with § citations) for a question.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "k": {"type": "integer", "default": 3}},
                    "required": ["query"]}},
    {"name": "submit_claim", "description": "Submit the claim to the mock claims store; returns claim ID and status (SUBMITTED or PENDING_DOCS).",
     "parameters": {"type": "object", "properties": {"claim": {"type": "object"}, "employee_id": {"type": "string"}},
                    "required": ["claim", "employee_id"]}},
    {"name": "attach_receipt", "description": "Attach a receipt reference (e.g. R-1042 or taxi.pdf) to a submitted claim and re-evaluate it.",
     "parameters": {"type": "object", "properties": {"claim_id": {"type": "string"}, "receipt_ref": {"type": "string"},
                                                     "category": {"type": "string"}},
                    "required": ["claim_id", "receipt_ref"]}},
    {"name": "get_claim_status", "description": "Look up a submitted claim by ID.",
     "parameters": {"type": "object", "properties": {"claim_id": {"type": "string"}}, "required": ["claim_id"]}},
]


class ToolRegistry:
    def __init__(self, db: Optional[Database] = None, engine: Optional[PolicyEngine] = None,
                 index: Optional[PolicyIndex] = None):
        self.db = db or Database(":memory:")
        self.store = ClaimsStore(self.db)
        self.engine = engine or PolicyEngine(fx=FxTable())
        self.index = index or PolicyIndex()
        self._employees = {e["employee_id"]: e for e in json.loads((DATA_DIR / "employees.json").read_text())}
        self.trace: list[dict[str, Any]] = []

    # ---- bookkeeping ------------------------------------------------------------------
    def _log(self, name: str, args: dict, t0: float, ok: bool = True) -> None:
        self.trace.append({"tool": name, "args": args, "ms": round((time.perf_counter() - t0) * 1000, 2), "ok": ok})

    def drain_trace(self) -> list[dict[str, Any]]:
        t, self.trace = self.trace, []
        return t

    # ---- tools ------------------------------------------------------------------------
    def lookup_employee(self, employee_id: str) -> dict:
        t0 = time.perf_counter()
        emp = self._employees.get((employee_id or "").upper())
        self._log("lookup_employee", {"employee_id": employee_id}, t0, ok=emp is not None)
        return {"found": emp is not None, "employee": emp}

    def convert_currency(self, amount: float, currency: str, on_date: date) -> dict:
        t0 = time.perf_counter()
        try:
            inr, rate, rdate = self.engine.fx.to_inr(amount, currency, on_date)
        except (UnsupportedCurrency, NoRateAvailable) as e:
            self._log("convert_currency", {"amount": amount, "currency": currency}, t0, ok=False)
            return {"ok": False, "error": str(e)}
        self._log("convert_currency", {"amount": amount, "currency": currency, "on": str(on_date)}, t0)
        return {"ok": True, "amount_inr": inr, "rate": rate, "rate_date": rdate.isoformat()}

    def check_policy(self, claim: ClaimDraft, employee_id: str) -> ClaimAssessment:
        t0 = time.perf_counter()
        emp = self._employees.get((employee_id or "").upper(), {})
        # a re-assessed *stored* claim must not collide with its own earlier copy
        history = self.store.past_items(employee_id, exclude_claim_id=claim.claim_id) if employee_id else []
        result = self.engine.assess_claim(claim, grade=emp.get("grade", "G3"), history=history)
        self._log("check_policy", {"items": len(claim.items), "employee_id": employee_id}, t0)
        return result

    def search_policy(self, query: str, k: int = 3) -> list[dict]:
        t0 = time.perf_counter()
        hits = self.index.search(query, k=k)
        self._log("search_policy", {"query": query, "k": k, "hits": [h.cid for h in hits]}, t0)
        return [h.__dict__ for h in hits]

    def submit_claim(self, claim: ClaimDraft, employee_id: str) -> dict:
        t0 = time.perf_counter()
        claim = claim.model_copy(update={"employee_id": employee_id})
        assessment = self.check_policy(claim, employee_id)
        status = "SUBMITTED" if assessment.status == "READY" else "PENDING_DOCS"
        claim_id = self.store.save_claim(claim, assessment, status)
        self._log("submit_claim", {"claim_id": claim_id, "status": status}, t0)
        return {"claim_id": claim_id, "status": status, "assessment": assessment}

    @staticmethod
    def valid_receipt_ref(ref: str) -> bool:
        return bool(RECEIPT_RE.match((ref or "").strip()))

    def attach_receipt(self, claim_id: str, receipt_ref: str, category: Optional[str] = None) -> dict:
        """Attach a receipt to the first item still missing one (optionally narrowed by category) and re-evaluate."""
        t0 = time.perf_counter()
        rec = self.store.get_claim(claim_id)
        if rec is None:
            self._log("attach_receipt", {"claim_id": claim_id}, t0, ok=False)
            return {"ok": False, "error": "claim_not_found"}
        if not self.valid_receipt_ref(receipt_ref):
            self._log("attach_receipt", {"claim_id": claim_id}, t0, ok=False)
            return {"ok": False, "error": "invalid_receipt_ref"}
        claim: ClaimDraft = rec["claim"]
        assessment: ClaimAssessment = rec["assessment"]
        needing = [a.index for a in assessment.items if any(d.code == "receipt" for d in a.missing_docs)]
        if category:
            narrowed = [i for i in needing if claim.items[i].category == category]
            needing = narrowed or needing
        if not needing:
            self._log("attach_receipt", {"claim_id": claim_id}, t0, ok=False)
            return {"ok": False, "error": "no_item_needs_receipt"}
        target = needing[0]
        claim.items[target].receipt_ref = receipt_ref.strip()
        new_assessment = self.check_policy(claim, claim.employee_id or "")
        status = "SUBMITTED" if new_assessment.status == "READY" else rec["status"]
        self.store.update_claim(claim_id, claim, new_assessment, status)
        self._log("attach_receipt", {"claim_id": claim_id, "item": target, "ref": receipt_ref}, t0)
        return {"ok": True, "claim_id": claim_id, "status": status, "item_index": target,
                "category": claim.items[target].category, "assessment": new_assessment, "claim": claim}

    def get_claim_status(self, claim_id: str) -> dict:
        t0 = time.perf_counter()
        rec = self.store.get_claim(claim_id)
        self._log("get_claim_status", {"claim_id": claim_id}, t0, ok=rec is not None)
        if rec is None:
            return {"found": False}
        return {"found": True, **rec}

    # ---- schema dispatcher (what an LLM function-call would hit) -----------------------
    def dispatch(self, name: str, args: dict) -> Any:
        if name == "lookup_employee":
            return self.lookup_employee(**args)
        if name == "convert_currency":
            return self.convert_currency(args["amount"], args["currency"], date.fromisoformat(args["on_date"]))
        if name == "check_policy":
            return self.check_policy(ClaimDraft.model_validate(args["claim"]), args["employee_id"]).model_dump()
        if name == "search_policy":
            return self.search_policy(args["query"], args.get("k", 3))
        if name == "submit_claim":
            return self.submit_claim(ClaimDraft.model_validate(args["claim"]), args["employee_id"])
        if name == "attach_receipt":
            return self.attach_receipt(args["claim_id"], args["receipt_ref"], args.get("category"))
        if name == "get_claim_status":
            return self.get_claim_status(args["claim_id"])
        raise ValueError(f"unknown tool: {name}")
