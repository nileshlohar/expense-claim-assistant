"""NLU facade (module M1): preprocess -> rule extraction -> intent -> optional LLM fallback.

The LLM never overrides what the rules found with high confidence; it only fills gaps, and every value it
returns is re-validated (category whitelist, positive amount, ISO date not in the future).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from app import config
from app.nlu import prompts
from app.nlu.context import NLUContext
import re

from app.nlu.extractor import CATEGORIES, detect_categories, detect_item_index, extract_purpose, extract_slots
from app.nlu.intent import INTENTS, classify
from app.nlu.llm_client import LLMClient, NullClient, parse_json_object
from app.nlu.preprocess import normalize, fix_typos
from app.schemas import NLUResult

_FREE_TEXT_SLOTS = ("purpose", "attendees")
# spelled-out numbers ("four hundred fifty") are beyond the regex parser: a good moment to consult the LLM
_SPELLED_NUMBER = re.compile(r"\b(hundred|thousand|lakh|crore|dozen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
                             r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)\b", re.I)


_LLM_ALLOWED_INTENTS = ("start_claim", "provide_info", "correct", "remove_item", "ask_policy", "check_status",
                        "attach_receipt", "show_summary", "out_of_scope")


class NLU:
    def __init__(self, llm: Optional[LLMClient] = None):
        self.llm: LLMClient = llm or NullClient()

    def parse(self, text: str, ctx: Optional[NLUContext] = None) -> NLUResult:
        ctx = ctx or NLUContext()
        text = fix_typos(normalize(text))
        slots, errors = extract_slots(text, ctx)
        # While the bot waits for a free-text answer (purpose / attendees), words like "workshop" or "dinner"
        # inside that answer are not a new expense unless an amount/date or an "also/another" cue is present.
        if ctx.pending_slot in _FREE_TEXT_SLOTS and not any(k in slots for k in ("amount", "date")) and not slots.get("new_item"):
            slots.pop("category", None)
        intent, conf = classify(text, slots, ctx)

        # free-text answers to a pending question (purpose) are captured only when nothing else matched
        if (intent in ("provide_info", "out_of_scope") and ctx.pending_slot == "purpose"
                and not any(k in slots for k in ("amount", "date", "category", "receipt_ref", "new_item"))):
            purpose = extract_purpose(text, pending=True)
            if purpose:
                slots["purpose"] = purpose
                intent, conf = "provide_info", max(conf, 0.8)
        elif "purpose" not in slots and intent in ("start_claim", "provide_info", "correct"):
            purpose = extract_purpose(text, pending=False)
            if purpose:
                slots["purpose"] = purpose

        if intent in ("correct", "remove_item", "attach_receipt"):
            self._resolve_target(text, slots, intent)

        result = NLUResult(intent=intent, confidence=conf, slots=slots, errors=errors)

        needs_llm = conf < config.INTENT_CONFIDENCE_THRESHOLD or (
            intent in ("start_claim", "provide_info") and not any(k in slots for k in ("amount", "category", "date")) and len(text.split()) >= 4
            and ctx.pending_slot not in _FREE_TEXT_SLOTS + ("receipt_ref", "pre_approval_id"))
        if (intent in ("start_claim", "provide_info", "correct") and "amount" not in slots and _SPELLED_NUMBER.search(text)
                and ctx.pending_slot not in _FREE_TEXT_SLOTS):
            needs_llm = True
        if needs_llm and self.llm.available:
            result = self._llm_fallback(text, ctx, result)
        return result

    # ------------------------------------------------------------------------------------
    @staticmethod
    def _resolve_target(text: str, slots: dict[str, Any], intent: str) -> None:
        """Work out WHICH item a correction/removal/receipt refers to, and separate that from the new value.

        'change the taxi to 2400'          -> target category=taxi, new amount
        'it was lodging not meals'         -> new category=lodging, target category=meals
        'actually 2,400 not 2,000'         -> new amount, target = item whose amount is 2000
        'remove item 2' / 'drop the hotel' -> target index / category
        """
        target: dict[str, Any] = {}
        idx = detect_item_index(text)
        if idx is not None:
            target["index"] = idx
        if "old_amount" in slots:
            target["old_amount"] = slots.pop("old_amount")
        cats = detect_categories(text)
        others = any(k in slots for k in ("amount", "date", "nights", "attendees"))
        if intent in ("remove_item", "attach_receipt") and cats:
            target["category"] = cats[0]
            slots.pop("category", None)
        elif intent == "correct" and cats:
            if len(cats) >= 2 and re.search(r"\b(not|instead of|rather than)\b", text, re.I):
                slots["category"], target["category"] = cats[0], cats[1]
            elif others:
                target["category"] = cats[0]       # the category names the item; the other slot is the change
                slots.pop("category", None)
        if target:
            slots["target"] = target

    # ------------------------------------------------------------------------------------
    def _llm_fallback(self, text: str, ctx: NLUContext, base: NLUResult) -> NLUResult:
        system = prompts.EXTRACTION_SYSTEM.replace("{today}", ctx.today.isoformat()).replace(
            "{yesterday}", (ctx.today - timedelta(days=1)).isoformat())
        user = prompts.EXTRACTION_USER.format(pending=ctx.pending_slot or "none", text=text.replace('"', "'"))
        obj = parse_json_object(self.llm.generate(system, user, max_tokens=160))
        if not obj:
            return base
        slots = dict(base.slots)
        errors = list(base.errors)
        clean = self._validate_llm_slots(obj, ctx, errors)
        llm_intent = obj.get("intent")
        intent = base.intent
        # The LLM may only re-label a low-confidence turn with a *content* intent. Control intents (yes/no/submit/cancel,
        # greet/thanks/...) stay rule-only: a small model's wrong guess there could submit or discard a claim.
        if base.confidence < config.INTENT_CONFIDENCE_THRESHOLD and llm_intent in _LLM_ALLOWED_INTENTS:
            intent = llm_intent
        elif base.intent in ("start_claim", "provide_info") and "amount" not in base.slots \
                and llm_intent in ("correct", "ask_policy", "out_of_scope"):
            intent = llm_intent                 # a turn where the rules found an amount is an expense statement: keep it
        if intent == "correct" and not ctx.has_items:
            intent = base.intent if base.intent != "correct" else "provide_info"   # nothing to correct yet
        if intent == "correct":
            # a correction changes values; invented categories/nights (small models copy prompt examples) are dropped
            clean.pop("category", None)
            if not re.search(r"\bnights?\b", text.lower()):
                clean.pop("nights", None)
        for k, v in clean.items():
            slots.setdefault(k, v)             # rules win on conflicts
        return NLUResult(intent=intent, confidence=max(base.confidence, 0.65), slots=slots, source="rules+llm", errors=errors)

    @staticmethod
    def _validate_llm_slots(obj: dict[str, Any], ctx: NLUContext, errors: list[str]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if obj.get("category") in CATEGORIES:
            out["category"] = obj["category"]
        try:
            amt = float(obj["amount"]) if obj.get("amount") is not None else None
            if amt is not None:
                if amt > 0:
                    out["amount"] = amt
                else:
                    errors.append("amount_not_positive")
        except (TypeError, ValueError):
            pass
        if isinstance(obj.get("currency"), str) and obj["currency"].upper() in ("INR", "USD", "EUR", "GBP", "AED", "SGD"):
            out["currency"] = obj["currency"].upper()
        if obj.get("date"):
            try:
                d = date.fromisoformat(str(obj["date"]))
                if d > ctx.today:
                    errors.append("date_in_future")
                else:
                    out["date"] = d.isoformat()
            except ValueError:
                errors.append("date_invalid")
        try:
            if obj.get("nights") is not None and int(obj["nights"]) > 0:
                out["nights"] = int(obj["nights"])
        except (TypeError, ValueError):
            pass
        if isinstance(obj.get("attendees"), list):
            names = [str(n).strip() for n in obj["attendees"] if str(n).strip()]
            if names:
                out["attendees"] = names
        if isinstance(obj.get("receipt_ref"), str) and obj["receipt_ref"].strip():
            out["receipt_ref"] = obj["receipt_ref"].strip()
        return out
