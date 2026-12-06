"""Response generation (module M2; course L2/L7): templates, claim summaries and grounded policy answers.

Policy answers are *extractive by default* (the retrieved clause text is quoted with its § citation), so they
are exact and cannot hallucinate limits. If an LLM backend is available it may paraphrase, but the answer is
only accepted when it cites a retrieved clause and reproduces every number found in the clauses.
"""
from __future__ import annotations

import re
from typing import Optional

from app.backend.policy_engine import PolicyEngine
from app.nlu import prompts
from app.nlu.llm_client import LLMClient, NullClient
from app.schemas import ClaimAssessment, ClaimDraft, ItemAssessment, ItemStatus, LineItem

SUPPORTED_CURRENCIES = "INR, USD, EUR, GBP, AED, SGD"
FINANCE_DESK = "finance-help@acme.example"


def inr(x: float) -> str:
    return f"₹{x:,.0f}" if abs(x - round(x)) < 0.005 else f"₹{x:,.2f}"


def money(amount: float, currency: str) -> str:
    return inr(amount) if currency == "INR" else f"{amount:,.2f} {currency}"


class NLG:
    def __init__(self, engine: PolicyEngine, llm: Optional[LLMClient] = None):
        self.engine = engine
        self.llm: LLMClient = llm or NullClient()

    # ------------------------------------------------------------------ naming helpers
    def label(self, item: LineItem) -> str:
        return self.engine.category_label(item.category).split(" (")[0].lower() if item.category else "expense"

    def describe(self, item: LineItem, idx: int, total: int) -> str:
        lab = self.label(item)
        return f"your {lab} expense" if total == 1 else f"item {idx + 1} ({lab})"

    # ------------------------------------------------------------------ questions
    def ask(self, slot: str, item: Optional[LineItem], idx: int, total: int, retry: int = 0) -> str:
        q = self._ask(slot, item, idx, total, retry)
        if retry and total > 1 and slot not in ("employee_id", "purpose"):
            q += f" (Or say 'remove item {idx + 1}' to drop it.)"
        return q

    def _ask(self, slot: str, item: Optional[LineItem], idx: int, total: int, retry: int = 0) -> str:
        sorry = "Sorry, I didn't catch that. " if retry else ""
        what = self.describe(item, idx, total) if item and item.category else (
            "this expense" if total <= 1 else f"item {idx + 1}")
        if slot == "employee_id":
            return f"{sorry}Please tell me your employee ID (for example E1001) so I can look up your grade and cost centre."
        if slot == "category":
            miss = ("I couldn't match that to a category the policy covers. " if retry else "")
            return (f"{miss}What type of expense is {what if item and item.category else 'this'}? I can handle: meals, taxi/cab, air travel, train/bus/metro, lodging, "
                    "client entertainment, office supplies, internet/phone, or training.")
        if slot == "amount":
            return f"{sorry}What was the amount for {what}? (for example ₹2,400 or 45 USD)"
        if slot == "date":
            return f"{sorry}On what date did {what} happen? (for example yesterday, 3 Dec, or 2026-12-03)"
        if slot == "nights":
            return f"{sorry}How many nights was the stay? (the lodging limit is applied per night, §5.2)"
        if slot == "attendees":
            return f"{sorry}Who attended besides you? Please give their names, for example 'Rahul Sharma, Meena Iyer' (§6.2)."
        if slot == "pre_approval_id":
            sec = "§9.1" if item and item.category == "training" else "§10.3"
            return f"{sorry}{what.capitalize()} needs a manager pre-approval ID ({sec}). What is the ID (for example PA-1234)? Say 'none' if you don't have one."
        if slot == "receipt_ref":
            doc = self.engine.categories[item.category]["doc_name"] if item and item.category else "Receipt"
            doc = doc[0].lower() + doc[1:]
            required = item is not None and self.engine.requires_receipt(item)
            if required:
                return (f"{sorry}Do you have the {doc} for {what}? Share the receipt number or file name "
                        "(for example R-1042 or taxi.pdf), or say 'no receipt'.")
            return (f"{sorry}A receipt is optional for {what} at this amount (§2.1). Share a receipt number "
                    "if you have one, or say 'no receipt'.")
        if slot == "purpose":
            return f"{sorry}What is the business purpose of this claim? (for example 'client visit to Pune') (§1.5)"
        return f"{sorry}Could you tell me the {slot.replace('_', ' ')}?"

    def clarify_travel(self, item_label: str) -> str:
        return ("That could be a few different things in the policy. Was it a flight (air travel, §4.1), "
                "a train/bus/metro ticket (§4.4), or a taxi/cab (§4.2)?")

    def error_text(self, code: str) -> str:
        return {
            "amount_not_positive": "The amount must be greater than zero.",
            "nights_not_positive": "The number of nights must be at least 1.",
            "date_in_future": "That date is in the future - expenses can only be claimed after they happen (§1.2).",
            "date_invalid": "That isn't a valid calendar date.",
            "attendees_names_needed": "I need the attendees' names, not just a headcount (§6.2).",
            "unsupported_currency": f"I can only convert these currencies: {SUPPORTED_CURRENCIES}.",
        }.get(code, "I couldn't use that value.")

    # ------------------------------------------------------------------ claim presentation
    def item_line(self, item: LineItem, idx: int, ia: Optional[ItemAssessment]) -> str:
        lab = self.engine.category_label(item.category).split(" (")[0] if item.category else "Expense"
        parts = [f"{idx + 1}. {lab}: {money(item.amount, item.currency) if item.amount is not None else '(amount?)'}"]
        if item.currency != "INR" and ia and ia.fx_rate:
            parts[0] += f" = {inr(ia.claimed_inr)} @ {ia.fx_rate} ({ia.fx_rate_date})"
        if item.date:
            parts.append(item.date.strftime("%d %b %Y"))
        if item.nights:
            parts.append(f"{item.nights} night{'s' if item.nights > 1 else ''}")
        if item.attendees:
            parts.append("with " + ", ".join(item.attendees))
        if item.receipt_ref and item.receipt_ref != "NONE":
            parts.append(f"receipt {item.receipt_ref}")
        elif item.receipt_ref == "NONE":
            parts.append("no receipt")
        line = " | ".join(parts)
        if ia:
            line += f"  -> [{ia.status.value}] reimbursable {inr(ia.reimbursable_inr)}"
        return line

    def findings(self, a: ClaimAssessment) -> list[str]:
        out: list[str] = []
        for ia in a.items:
            for issue in ia.issues:
                out.append(f"- Item {ia.index + 1}: {issue.message} [Policy §{issue.section}]")
            for doc in ia.missing_docs:
                out.append(f"- Item {ia.index + 1}: missing {doc.name} [Policy §{doc.section}]")
        for doc in a.claim_missing_docs:
            out.append(f"- Claim: missing {doc.name} [Policy §{doc.section}]")
        return out

    def outstanding(self, a: ClaimAssessment) -> list[str]:
        """Only what the employee still has to provide (missing documents), not informational policy findings."""
        out = [f"- Item {ia.index + 1}: {d.name} [Policy §{d.section}]" for ia in a.items for d in ia.missing_docs]
        out += [f"- Claim: {d.name} [Policy §{d.section}]" for d in a.claim_missing_docs]
        return out

    def review(self, claim: ClaimDraft, a: ClaimAssessment, name: Optional[str] = None) -> str:
        lines = [f"Here is your claim{' for ' + name if name else ''}:"]
        by_idx = {ia.index: ia for ia in a.items}
        for i, item in enumerate(claim.items):
            lines.append("  " + self.item_line(item, i, by_idx.get(i)))
        if claim.purpose:
            lines.append(f"Purpose: {claim.purpose}")
        lines.append(f"Total claimed {inr(a.total_claimed_inr)} | reimbursable {inr(a.total_reimbursable_inr)} | "
                     f"approval: {a.approval_tier} [Policy §{a.approval_section}]")
        f = self.findings(a)
        if f:
            lines.append("Policy findings:")
            lines.extend(f)
        lines.append(self.confirm_question(a))
        return "\n".join(lines)

    def confirm_question(self, a: ClaimAssessment) -> str:
        if a.status == "READY":
            return "Everything is in order. Shall I submit this claim? (yes / change something / add another expense)"
        if a.status == "PENDING_DOCS":
            return ("Some documents are missing. If I submit now, the claim is saved as PENDING_DOCS and is not paid until you "
                    "attach them (§2.4). Submit now? (yes / change something / add another expense)")
        return ("None of these items is reimbursable as claimed. Please correct an item (for example 'change the date to 3 Dec') "
                "or say 'reset' to start over.")

    def submitted(self, claim_id: str, status: str, a: ClaimAssessment) -> str:
        if status == "SUBMITTED":
            return (f"Done - claim {claim_id} is submitted for approval ({a.approval_tier}). "
                    f"Reimbursable amount: {inr(a.total_reimbursable_inr)}. You can ask me for its status any time.")
        docs = "; ".join(sorted({d.name for ia in a.items for d in ia.missing_docs} | {d.name for d in a.claim_missing_docs}))
        return (f"Claim {claim_id} is saved as PENDING_DOCS. Still needed: {docs}. "
                "Attach them later, for example: 'attach receipt R-1042 for the dinner'.")

    # ------------------------------------------------------------------ policy QA (grounded)
    def policy_answer(self, question: str, hits: list[dict]) -> tuple[str, list[str]]:
        if not hits:
            return ("I couldn't find that in the expense policy. Try asking about limits, receipts, deadlines or approvals.", [])
        top = hits[0]["score"]
        chosen = [h for h in hits if h["score"] >= 0.6 * top][:2]
        cites = [h["cid"] for h in chosen]
        extractive = "According to the expense policy: " + " ".join(f"{h['text']} [Policy {h['cid']}]" for h in chosen)

        if self.llm.available:
            context = "\n".join(f"[Policy {h['cid']}] {h['title']}: {h['text']}" for h in hits)
            raw = self.llm.generate(prompts.GROUNDED_ANSWER_SYSTEM,
                                    prompts.GROUNDED_ANSWER_USER.format(context=context, question=question), max_tokens=160)
            if raw and self._grounded(raw, hits):
                return raw.strip(), [c for c in re.findall(r"§\d+\.\d+", raw) if c in {h["cid"] for h in hits}] or cites
        return extractive, cites

    @staticmethod
    def _grounded(answer: str, hits: list[dict]) -> bool:
        """Accept an LLM paraphrase only if it cites a retrieved clause and introduces no unseen numbers."""
        cited = set(re.findall(r"§\d+\.\d+", answer))
        if not cited or not cited <= {h["cid"] for h in hits}:
            return False
        source_nums = set(re.findall(r"\d[\d,]*", " ".join(h["text"] + h["cid"] for h in hits)))
        norm = lambda s: s.replace(",", "")  # noqa: E731
        answer_nums = {norm(n) for n in re.findall(r"\d[\d,]*", re.sub(r"§\d+\.\d+", "", answer))}
        return answer_nums <= {norm(n) for n in source_nums}

    # ------------------------------------------------------------------ canned replies
    GREETING = ("Hi, I'm ClaimBot - I help you file expense claims, check them against the expense policy, and flag any missing documents. "
                "Tell me what you'd like to claim, for example: 'taxi ₹450 yesterday'.")
    HELP = ("I can: (1) take your expense details step by step, (2) apply the expense policy (limits, receipts, approvals), "
            "(3) answer policy questions with citations, (4) let you correct or remove items, (5) submit the claim and track it, "
            "and (6) attach receipts later. Try: 'client dinner for ₹8000 yesterday' or 'what is the meal limit?'")
    OUT_OF_SCOPE = ("I can only help with expense claims and the expense policy. Tell me an expense (for example 'hotel ₹12000 for 2 nights from 3-5 Dec') "
                    "or ask a policy question.")
    THANKS = "You're welcome! Let me know if you'd like to file or check another claim."
    GOODBYE = "Goodbye! Your draft stays saved in this session if you come back."
    EMPTY = "I didn't catch anything - what would you like to claim?"
    TOO_LONG = "That message is too long for me to process. Please keep it under 1000 characters."
    GIVE_UP = ("I'm still not able to capture that. Please contact the finance desk ({desk}) for help, "
               "or type 'reset' to start over. You can also tell me the value again in a different way.")
