"""Rule-based intent classification with a confidence score (module M1).

Priority-ordered, context-aware rules. Anything the rules cannot place gets a low confidence so the
pipeline can consult the LLM fallback (when one is configured).
"""
from __future__ import annotations

import re
from typing import Any

from app.nlu.context import NLUContext

INTENTS = [
    "greet", "goodbye", "thanks", "help", "cancel", "confirm_yes", "confirm_no", "submit", "check_status",
    "attach_receipt", "remove_item", "correct", "ask_policy", "show_summary", "start_claim", "provide_info",
    "out_of_scope", "empty",
]

_R = lambda p: re.compile(p, re.I)  # noqa: E731

GREET = _R(r"^(hi|hello|hey|hiya|namaste|good (morning|afternoon|evening))\b[\s!.,]*(there|bot|claimbot|assistant)?[\s!.]*$")
GOODBYE = _R(r"\b(bye|goodbye|see you|that'?s all|nothing else|no more|all done|i'?m done)\b")
THANKS = _R(r"\b(thanks|thank you|thx|cheers|much appreciated)\b")
HELP = _R(r"\b(help|what can you do|how does this work|how do i use|what do you do|who are you)\b")
CANCEL = _R(r"\b(cancel|start over|start again|reset|discard (everything|all|the claim)|clear (everything|all|the claim)|abort|never ?mind)\b")
YES = _R(r"^(yes|yeah|yep|yup|sure|ok(ay)?|correct|confirm(ed)?|go ahead|please do|looks good|that'?s (right|correct)|do it|proceed|sounds good|yes please|submit it|yes submit( it)?|yes,? ?(go ahead|submit|please))[\s!.]*$")
NO = _R(r"^(no|nope|nah|not yet|negative|wait|hold on|no thanks|no,? not (yet|now))[\s!.]*$")
SUBMIT = _R(r"^(please )?(submit|file|send)( it| this| the claim| my claim| claim| now| it now)?[\s!.]*$")
STATUS = _R(r"\b(status|track|where is my claim|progress|what happened to)\b")
ATTACH = _R(r"\b(attach|upload|add|here(?:'s| is)|i have|i(?:'ve| have) got|sending)\b.*\b(receipts?|invoices?|bills?|tickets?|boarding pass|proof|docs?|documents?|files?|pdf|attachment|scan)\b|\b(attach|upload|add)\b.*[\w\-]+\.(pdf|png|jpe?g)\b|\b(receipts?|invoices?)\b\s*(?:no\.?|number|#|id|ref)?\s*[:\-]?\s*(R(?:-\d+|\d{2,})|[\w\-]+\.(pdf|png|jpe?g))")
REMOVE = _R(r"\b(remove|delete|drop|scrap|take out|get rid of|cancel)\b.*\b(item|expense|entry|line|taxi|cab|hotel|lodging|meal|lunch|dinner|flight|ticket|training|course|internet|supplies|first|second|third|last|\d)\b")
CORRECT = _R(r"\b(actually|correction|i meant|i mean|instead|rather than|wrong|mistake|typo|sorry,? (it|that)|not (?:rs\.?|₹|\$)?\d)\b|"
             r"\b(change|update|edit|modify|fix|correct|make it|set it|amend|revise)\b|^no[, ]+(it|that|the)\b|\b(it|that|this) (was|is|should be)\b.*\b(not|instead of)\b")
POLICY_WORDS = _R(r"\b(policy|limit|limits|cap|allowed|allow|eligible|reimbursable|reimburse|can i claim|can i expense|can i get|am i allowed|how long|have to submit|time limit|within how|is it ok|is it okay|how much|how many days|deadline|who approves|approval|approve|do i need|need to|required|covered|rule|rules|maximum|max|window|days to|permitted)\b")
QUESTION = _R(r"\?|^(what|how|can|could|do|does|is|are|who|when|which|am|should|will)\b")
SUMMARY = _R(r"\b(summary|summari[sz]e|total|what have i (added|entered|got)|show (me )?(my |the )?(claim|items|expenses|draft)|list (my |the )?(items|expenses)|so far|review (my )?claim)\b")
PAST_SPEND = _R(r"\b(spent|paid|bought|booked|took|taken|stayed|had|ordered|cost)\b")
CLAIM_CUES = _R(r"\b(claim|reimburse(ment)?|expense|expenses|spent|paid|bought|booked|took|taken|stayed|had|ordered)\b")


def classify(text: str, slots: dict[str, Any], ctx: NLUContext) -> tuple[str, float]:
    """Return (intent, confidence)."""
    t = text.strip()
    if not t:
        return "empty", 1.0
    low = t.lower()
    has_amount = "amount" in slots
    content_slots = {k for k in slots if k in ("amount", "date", "category", "nights", "attendees", "receipt_ref", "pre_approval_id")}

    if "employee_id" in slots and not content_slots and len(low.split()) <= 8 and not (QUESTION.search(low) and POLICY_WORDS.search(low)):
        return "provide_info", 0.9
    if CANCEL.search(low) and len(low.split()) <= 6:
        return "cancel", 0.95
    if GREET.match(low):
        return "greet", 0.95
    if THANKS.search(low) and len(low.split()) <= 6 and not content_slots:
        return "thanks", 0.9
    if GOODBYE.search(low) and len(low.split()) <= 6 and not content_slots:
        return "goodbye", 0.9
    if HELP.search(low) and len(low.split()) <= 8 and not content_slots:
        return "help", 0.9

    # short answers to the bot's own question take priority over free-form rules
    if ctx.pending_slot in ("receipt_ref", "pre_approval_id") and ("said_yes_without_id" in slots or slots.get(ctx.pending_slot) == "NONE"):
        return "provide_info", 0.95
    if YES.match(low):
        return "confirm_yes", 0.95
    if NO.match(low):
        return "confirm_no", 0.95
    if SUBMIT.match(low):
        return "submit", 0.95

    if "claim_id" in slots and (STATUS.search(low) or len(low.split()) <= 4) and "receipt_ref" not in slots:
        return "check_status", 0.9
    if STATUS.search(low) and ("claim" in low or len(low.split()) <= 4) and not has_amount and not ctx.pending_slot:
        return "check_status", 0.85
    if ctx.last_receipt_ref and "receipt_ref" in slots and re.search(r"\b(attach|add|upload|move|put|link)\s+(it|that|this|same)\b(?!\s+(was|is)\b)", low) and not has_amount:
        return "attach_receipt", 0.85            # 'attach it to item 1': 'it' = the file mentioned earlier
    if ctx.has_items and "receipt_ref" not in slots and re.search(r"\b(attach|upload)\s+(it|that|this)\b(?!\s+(was|is)\b)", low) and not has_amount:
        return "attach_receipt", 0.75            # 'attach it' with no file named anywhere: the bot will ask which file
    if ctx.pending_slot == "receipt_ref" and slots.get("receipt_ref") not in (None, "NONE"):
        return "provide_info", 0.95                 # the receipt id answers the question we just asked
    explicit_attach = re.search(r"\b(attach|upload|here(?:'s| is)|sending)\b", low)      # "add" alone is ambiguous: "add another train ticket 1350"
    asks_not_attaches = QUESTION.search(low) and not re.search(r"\b(attach|upload)\b", low)    # "deadline for sending in my bills?"
    if ATTACH.search(low) and not asks_not_attaches and ("receipt_ref" in slots or re.search(r"\b(receipts?|invoices?|bills?|tickets?|boarding pass|proof|docs?|documents?|files?|pdf|attachment|scan)\b", low)) \
            and (explicit_attach or not (has_amount or "date" in slots)):
        return "attach_receipt", 0.9
    if REMOVE.search(low) and not has_amount:
        return "remove_item", 0.85
    if CORRECT.search(low) and (content_slots or ctx.has_items):
        return "correct", 0.85

    # a question about the rules, even if it mentions an amount ("who approves claims above 25000?"),
    # unless the user is describing money they actually spent
    if QUESTION.search(low) and POLICY_WORDS.search(low) and "date" not in slots and not (has_amount and PAST_SPEND.search(low)):
        return "ask_policy", 0.85
    if SUMMARY.search(low) and not has_amount:
        return "show_summary", 0.85

    if content_slots == {"category"} and QUESTION.search(low) and not ctx.pending_slot:
        return "ask_policy", 0.55           # a question naming only a category ("is there a ceiling for a hotel room?")
    if content_slots:
        return ("start_claim", 0.85) if CLAIM_CUES.search(low) and not ctx.has_items else ("provide_info", 0.85)
    if CLAIM_CUES.search(low):
        return "start_claim", 0.75
    if ctx.pending_slot and len(low.split()) <= 12:
        return "provide_info", 0.7          # free-text answer to a pending question (purpose, attendees, ...)
    if QUESTION.search(low) and POLICY_WORDS.search(low):
        return "ask_policy", 0.65
    return "out_of_scope", 0.4
