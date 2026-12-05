"""Deterministic expense-policy engine (module M3).

Rules live in ``data/categories.yaml`` (mirror of ``data/policy.md``). The engine is pure: it takes a
``ClaimDraft`` plus the employee record and returns a ``ClaimAssessment`` with per-item status,
reimbursable amount, policy issues (with § citations) and missing documents.

Keeping decisions in code (not in the LLM) makes them testable and auditable.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable, Optional

import yaml

from app.backend.fx import FxTable, NoRateAvailable, UnsupportedCurrency
from app.config import DATA_DIR, today as business_today
from app.schemas import (
    ClaimAssessment,
    ClaimDraft,
    Issue,
    ItemAssessment,
    ItemStatus,
    LineItem,
    MissingDoc,
)

NONE_MARK = "NONE"  # value stored when the user says "I have no receipt / pre-approval"


def _blank(v) -> bool:
    return v is None or v == "" or v == [] or v == NONE_MARK


class PolicyEngine:
    def __init__(self, rules_path=None, fx: Optional[FxTable] = None):
        self.rules = yaml.safe_load((rules_path or DATA_DIR / "categories.yaml").read_text())
        self.categories: dict = self.rules["categories"]
        self.fx = fx or FxTable()

    # ------------------------------------------------------------------ slot requirements
    def category_label(self, category: str) -> str:
        return self.categories[category]["label"]

    def amount_inr(self, item: LineItem) -> Optional[float]:
        """Item amount in INR using the dated FX rate; None if amount is not known yet."""
        if item.amount is None:
            return None
        on = item.date or business_today()
        try:
            return self.fx.to_inr(item.amount, item.currency, on)[0]
        except (UnsupportedCurrency, NoRateAvailable):
            return None

    def requires_pre_approval(self, item: LineItem) -> bool:
        cat = self.categories.get(item.category or "", {})
        if "pre_approval_id" in cat.get("requires", []):
            return True
        inr = self.amount_inr(item)
        return inr is not None and inr > self.rules["pre_approval_required_over_inr"]

    def requires_receipt(self, item: LineItem) -> bool:
        cat = self.categories.get(item.category or "")
        inr = self.amount_inr(item)
        if cat is None or inr is None:
            return False
        return inr > cat["receipt_over"]

    def required_slots(self, item: LineItem) -> list[str]:
        """Item-level slots, in the order the bot should ask for them."""
        if item.category is None:
            return ["category"]
        slots = ["amount", "date"]
        cat = self.categories[item.category]
        if "nights" in cat.get("requires", []):
            slots.append("nights")
        if "attendees" in cat.get("requires", []):
            slots.append("attendees")
        if self.requires_pre_approval(item):
            slots.append("pre_approval_id")
        slots.append("receipt_ref")  # always asked: tells us whether documents are on hand
        return slots

    def missing_slots(self, item: LineItem) -> list[str]:
        missing = []
        for slot in self.required_slots(item):
            val = getattr(item, slot)
            if slot in ("receipt_ref", "pre_approval_id"):
                if val is None:           # NONE_MARK counts as "answered: don't have it"
                    missing.append(slot)
            elif _blank(val):
                missing.append(slot)
        return missing

    # ------------------------------------------------------------------ assessment
    def assess_claim(
        self,
        claim: ClaimDraft,
        grade: str = "G3",
        history: Optional[Iterable[LineItem]] = None,
        today: Optional[date] = None,
    ) -> ClaimAssessment:
        today = today or business_today()
        history = list(history or [])
        results: list[ItemAssessment] = []
        seen: list[tuple[int, LineItem]] = []

        for idx, item in enumerate(claim.items):
            if self.missing_slots_for_assessment(item):
                continue  # incomplete items are not assessed yet
            res = self._assess_item(idx, item, claim, grade, today)
            dup = self._find_duplicate(item, seen, history)
            if dup is not None:
                res.issues.append(Issue(code="DUPLICATE", section="1.4",
                                        message=f"Possible duplicate of {dup} (same category, merchant, date and amount) - held for review."))
                res.status, res.reimbursable_inr = ItemStatus.REJECTED, 0.0
            results.append(res)
            seen.append((idx, item))

        total_claimed = round(sum(r.claimed_inr for r in results), 2)
        total_reimb = round(sum(r.reimbursable_inr for r in results), 2)
        claim_missing: list[MissingDoc] = []
        if results and _blank(claim.purpose):
            claim_missing.append(MissingDoc(code="purpose", name="Business purpose of the claim", section="1.5"))
        docs_count = sum(len(r.missing_docs) for r in results) + len(claim_missing)

        tier = next((t for t in self.rules["approval_tiers"] if t["max"] is None or total_claimed <= t["max"]), None)
        if not results:
            status = "EMPTY"
        elif total_reimb == 0:
            status = "NOT_REIMBURSABLE"
        elif docs_count:
            status = "PENDING_DOCS"
        else:
            status = "READY"
        return ClaimAssessment(
            items=results,
            total_claimed_inr=total_claimed,
            total_reimbursable_inr=total_reimb,
            approval_tier=tier["name"] if tier else None,
            approval_section=tier["section"] if tier else None,
            claim_missing_docs=claim_missing,
            missing_docs_count=docs_count,
            status=status,
        )

    def missing_slots_for_assessment(self, item: LineItem) -> list[str]:
        """Only category/amount/date (and nights for lodging) are needed to assess; documents are *findings*."""
        need = []
        if item.category is None:
            return ["category"]
        if item.amount is None:
            need.append("amount")
        if item.date is None:
            need.append("date")
        if "nights" in self.categories[item.category].get("requires", []) and _blank(item.nights):
            need.append("nights")
        return need

    def _assess_item(self, idx: int, item: LineItem, claim: ClaimDraft, grade: str, today: date) -> ItemAssessment:
        cat = self.categories[item.category]
        issues: list[Issue] = []
        docs: list[MissingDoc] = []

        try:
            inr, rate, rate_date = self.fx.to_inr(item.amount, item.currency, item.date)
        except UnsupportedCurrency:
            return ItemAssessment(index=idx, category=item.category, status=ItemStatus.REJECTED, issues=[
                Issue(code="UNSUPPORTED_CURRENCY", section="1.3", message=f"Currency {item.currency} is not supported.")])
        except NoRateAvailable as e:
            return ItemAssessment(index=idx, category=item.category, status=ItemStatus.REJECTED, issues=[
                Issue(code="NO_FX_RATE", section="1.3", message=str(e))])

        res = ItemAssessment(index=idx, category=item.category, status=ItemStatus.OK, claimed_inr=inr,
                             reimbursable_inr=inr, fx_rate=rate if item.currency != "INR" else None,
                             fx_rate_date=rate_date if item.currency != "INR" else None)

        # --- hard rejections -------------------------------------------------------
        if item.amount <= 0:
            issues.append(Issue(code="INVALID_AMOUNT", section="1.1", message="Amount must be greater than zero."))
        age = (today - item.date).days
        if age < 0:
            issues.append(Issue(code="FUTURE_DATE", section="1.2", message="The expense date is in the future."))
        elif age > self.rules["submission_window_days"]:
            issues.append(Issue(code="EXPIRED", section="1.2",
                                message=f"Expense is {age} days old; items must be submitted within "
                                        f"{self.rules['submission_window_days']} days."))
        if "alcohol" in item.flags:
            issues.append(Issue(code="ALCOHOL", section="3.3",
                                message="Alcohol is never reimbursable. Remove the alcohol portion and claim the food-only amount."))
        if issues:
            res.status, res.reimbursable_inr, res.issues = ItemStatus.REJECTED, 0.0, issues
            return res

        # --- caps ------------------------------------------------------------------
        cap_inr = self._cap_inr(cat, item, grade)
        if cap_inr is not None and inr > cap_inr:
            res.reimbursable_inr = cap_inr
            res.status = ItemStatus.CAPPED
            res.issues.append(Issue(code="OVER_CAP", section=cat["cap_section"],
                                    message=f"{cat['label']} limit is INR {cap_inr:,.0f}; the excess INR {inr - cap_inr:,.0f} is not reimbursable."))

        # --- documentation ---------------------------------------------------------
        if _blank(item.receipt_ref) and self.requires_receipt(item):
            docs.append(MissingDoc(code="receipt", name=cat["doc_name"], section=cat["receipt_section"]))
        if "attendees" in cat.get("requires", []) and not item.attendees:
            docs.append(MissingDoc(code="attendees", name="Names of all attendees", section="6.2"))
        if "business_purpose" in cat.get("requires", []) and _blank(claim.purpose):
            docs.append(MissingDoc(code="purpose", name="Business purpose", section="6.2"))
        if self.requires_pre_approval(item) and _blank(item.pre_approval_id):
            sec = "9.1" if item.category == "training" else "10.3"
            docs.append(MissingDoc(code="pre_approval", name="Manager pre-approval ID", section=sec))
        if docs:
            res.missing_docs = docs
            res.status = ItemStatus.NEEDS_DOCS
        return res

    def _cap_inr(self, cat: dict, item: LineItem, grade: str) -> Optional[float]:
        if "cap_per_night" in cat:
            per = cat["cap_per_night"].get(grade, cat["cap_per_night"]["default"])
            return float(per * (item.nights or 1))
        if "cap_per_attendee" in cat:
            return float(cat["cap_per_attendee"] * (len(item.attendees) + 1))  # + the employee (§6.1)
        cap = cat.get("cap_per_item")
        return float(cap) if cap is not None else None

    @staticmethod
    def _find_duplicate(item: LineItem, seen: list[tuple[int, LineItem]], history: list[LineItem]) -> Optional[str]:
        def same(a: LineItem, b: LineItem) -> bool:
            return (a.category, (a.merchant or "").lower(), a.date, a.amount, a.currency) == \
                   (b.category, (b.merchant or "").lower(), b.date, b.amount, b.currency)
        for i, other in seen:
            if same(item, other):
                return f"item {i + 1}"
        for other in history:
            if same(item, other):
                return "an item in an earlier claim"
        return None
