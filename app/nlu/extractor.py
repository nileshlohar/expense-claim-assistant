"""Rule-based slot extraction (module M1).

``extract_slots`` turns one user message into slot candidates (+ extraction errors). It is the first line of
NLU; the LLM extractor in ``pipeline.py`` only fills what these rules could not.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from app.nlu.context import NLUContext
from app.nlu.preprocess import NUMBER_WORDS, parse_amounts, parse_count, parse_date

CATEGORIES = ["meals", "taxi", "air_travel", "rail_bus", "lodging", "client_entertainment",
              "office_supplies", "internet_phone", "training"]

# ordered: first match wins (more specific categories first)
CATEGORY_RULES: list[tuple[str, re.Pattern]] = [
    ("client_entertainment", re.compile(
        r"\bclients?\b.*\b(dinner|lunch|breakfast|meal|drinks?|coffee|entertain\w*|party|outing)\b|"
        r"\b(dinner|lunch|breakfast|meal|coffee)\b.{0,40}\bwith\b(?:\s+(?:the|a|our|my|some|two|three|\d+))?\s+(?:\w+\s+){0,2}?clients?\b|\bentertain\w*\b|\bbusiness (dinner|lunch)\b", re.I)),
    ("lodging", re.compile(r"\b(hotel|lodging|accommodation|stayed|stay|airbnb|guest ?house|hostel)\b|\b\d+\s*nights?\b", re.I)),
    ("air_travel", re.compile(r"\b(flight|flights|airfare|air ?tickets?|airline|plane|indigo|vistara|air india|boarding pass)\b", re.I)),
    ("rail_bus", re.compile(r"\b(train|trains|railway|rail|irctc|bus|buses|volvo|metro|tram|local train|sleeper|vande bharat|rajdhani|shatabdi)\b", re.I)),
    ("taxi", re.compile(r"\b(taxi|taxis|cab|cabs|uber|ola|rapido|rickshaw|auto|autorickshaw|ride|cab fare)\b", re.I)),
    ("training", re.compile(r"\b(training|course|certification|workshop|conference fee|exam fee|udemy|coursera)\b", re.I)),
    ("internet_phone", re.compile(r"\b(internet|wi-?fi|broadband|mobile bill|phone bill|data pack|recharge)\b", re.I)),
    ("office_supplies", re.compile(r"\b(stationery|office suppl\w+|keyboard|mouse|monitor|notebooks?|printer|pens?|laptop (bag|stand)|headset|cable|supplies)\b", re.I)),
    ("meals", re.compile(r"\b(lunch|dinner|breakfast|meals?|food|snacks?|coffee|tea|restaurant)\b", re.I)),
]

_ALCOHOL = re.compile(r"\b(beer|beers|wine|whisk(?:e)?y|vodka|rum|cocktails?|alcohol|alcoholic|liquor|champagne|brandy|gin)\b", re.I)
_NO_ALCOHOL = re.compile(r"\b(no|without|excluding|except|minus|net of|exclude|excludes|food only)\b.{0,20}\b(alcohol|beer|wine|liquor|drinks?|whisk(?:e)?y)\b|\bfood only\b|\bno alcohol\b", re.I)
_NEW_ITEM_CUE = re.compile(r"\b(also|another|additional|one more|plus|and also|add(?:ing)?|second|new expense|new item|next one)\b", re.I)
_BRANDS = re.compile(r"\b(Uber|Ola|Rapido|Taj|Marriott|Hyatt|Oyo|IndiGo|Vistara|Zomato|Swiggy|Starbucks|Airtel|Jio|Amazon|Udemy|Coursera)\b")

_NONE_RECEIPT = re.compile(
    r"\b(no|without|don'?t have|do not have|dont have|lost|misplaced|missing|haven'?t (?:got|received)|didn'?t (?:get|take)|never got)\b.{0,25}\b(receipts?|invoices?|bills?|proof)\b|"
    r"\b(receipts?|invoices?|bills?)\b.{0,20}\b(not available|lost|missing|unavailable)\b", re.I)
_NONE_PREAPPROVAL = re.compile(r"\b(no|without|don'?t have|do not have|dont have|haven'?t got|not got|never got)\b.{0,25}\b(pre-?approval|approval|approved)\b", re.I)
_NEGATIVE_REPLY = re.compile(r"^(no|nope|nah|none|nothing|n/?a|not really|i don'?t|i do not|dont|don'?t have( it| one| any)?|no i don'?t( have( it| one)?)?)[.! ]*$", re.I)
_POSITIVE_REPLY = re.compile(r"^(yes|yeah|yep|yup|sure|i do|i have( it| one)?|have it|ok(ay)?|yes i do|yes i have( it)?)[.! ]*$", re.I)

_RECEIPT_ID = re.compile(r"\b(R(?:-\d+|\d{2,}))\b|\b([\w\-]+\.(?:pdf|png|jpe?g))\b", re.I)
_PREAPPROVAL_ID = re.compile(r"\b(PA-?\d+)\b", re.I)
_EMP_ID = re.compile(r"\b(E\d{4})\b", re.I)
_CLAIM_ID = re.compile(r"\bC-?(\d{1,6})\b", re.I)

_UNSUPPORTED_CUR = re.compile(r"\d\s*(yen|jpy|baht|thb|ringgit|myr|cad|aud|chf|cny|rmb|won|krw|rand|zar|nzd|hkd)\b", re.I)
_NAME_STOP = {"client", "clients", "team", "colleagues", "colleague", "friends", "friend", "customers", "customer",
              "the", "a", "an", "my", "our", "uber", "ola", "taj", "me", "us", "it", "was", "were", "is", "attendees",
              "people", "guests", "dinner", "lunch", "meeting", "and", "from", "at", "for", "on"}


def parse_receipt_ref(text: str) -> Optional[str]:
    m = _RECEIPT_ID.search(text)
    if not m:
        return None
    ref = m.group(1) or m.group(2)
    if m.group(1):                                    # normalise R1042 -> R-1042
        ref = "R-" + re.sub(r"\D", "", ref)
    return ref


# words that clearly mean "a transport expense" but not *which* one -> the bot asks a narrower question
AMBIGUOUS_TRAVEL = re.compile(r"\b(travel|travelling|traveling|trip|journey|transport|transportation|commute|commuting|ticket|tickets|fare|fares)\b", re.I)


_ATTACH_IT = re.compile(r"\b(attach|add|upload|move|put|link)\s+(?:it|that|this|the same(?: file| doc| document| receipt)?|same)\b(?!\s+(?:was|is)\b)", re.I)
_THEN_SUBMIT = re.compile(r"\b(?:and|then|&)\s+(?:please\s+)?(?:submit|file|send)(?:\s+(?:it|this|the claim|my claim))?\s*[.!]?$", re.I)
_FILENAME = re.compile(r"[\w\-]+\.(?:pdf|png|jpe?g)\b", re.I)


def strip_filenames(text: str) -> str:
    """File names are evidence, not descriptions: 'train.pdf' must not make the expense a train expense."""
    return _FILENAME.sub(" ", text)


def detect_category(text: str) -> Optional[str]:
    text = strip_filenames(text)
    for cat, pat in CATEGORY_RULES:
        if pat.search(text):
            return cat
    return None


def detect_categories(text: str) -> list[str]:
    """All categories mentioned, in order of appearance (used to tell the *target* of a correction from its new value)."""
    hits = []
    text = strip_filenames(text)
    for cat, pat in CATEGORY_RULES:
        m = pat.search(text)
        if m:
            hits.append((m.start(), cat))
    seen: list[str] = []
    for _, cat in sorted(hits):
        if cat not in seen:
            seen.append(cat)
    return seen


_ORDINALS = {"first": 0, "second": 1, "third": 2, "fourth": 3, "last": -1}


def detect_item_index(text: str) -> Optional[int]:
    """'item 2' -> 1 (zero-based); 'first/second/last item' -> 0/1/-1."""
    m = re.search(r"\bitem\s*#?\s*(\d+)\b|\b(?:expense|entry|line)\s*#?\s*(\d+)\b", text, re.I)
    if m:
        return int(m.group(1) or m.group(2)) - 1
    m = re.search(r"\b(first|second|third|fourth|last)\s+(?:item|expense|entry|one|line)\b", text, re.I)
    if m:
        return _ORDINALS[m.group(1).lower()]
    return None


def _clean_names(chunk: str, require_capital: bool) -> list[str]:
    names: list[str] = []
    for part in re.split(r",|\band\b|&|/", chunk):
        words = [w for w in re.findall(r"[A-Za-z][A-Za-z.'-]*", part) if w.lower() not in _NAME_STOP]
        if not words:
            continue
        if require_capital and not all(w[0].isupper() for w in words):
            continue
        names.append(" ".join(w.capitalize() if w.islower() else w for w in words))
    return names


def extract_attendees(text: str, pending: bool) -> list[str]:
    """Names after 'with ...' (capitalised), or the whole reply when the bot just asked for attendees."""
    if pending:
        chunk = re.sub(r"^(?:it was|they were|attendees(?: were| are)?|the attendees(?: were| are)?|with|just|only)\s+", "", text.strip(), flags=re.I)
        chunk = re.sub(r"\b(?:from|of|at)\s+[A-Z][\w&]*(?:\s+[A-Z][\w&]*)*\s*$", "", chunk)   # drop trailing "from Zenith"
        if re.search(r"\d", chunk) and not re.search(r"[A-Za-z]{3,}", re.sub(r"\d+\s*\w*", "", chunk)):
            return []
        return _clean_names(chunk, require_capital=False)
    m = re.search(r"\bwith\s+((?:[A-Z][\w.'-]*)(?:(?:\s*,\s*|\s+and\s+|\s+&\s+|\s+)[A-Z][\w.'-]*)*)", text)
    if not m:
        return []
    chunk = re.sub(r"\s+(?:Yesterday|Today|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|Rs|INR)\b.*$", "", m.group(1))
    return _clean_names(chunk, require_capital=True)


def extract_purpose(text: str, pending: bool) -> Optional[str]:
    t = text.strip()
    m = re.search(r"\b(?:business )?purpose(?: is| was|:)?\s+(.{3,80})", t, re.I)
    if m:
        return m.group(1).strip(" .!")
    m = re.search(r"\bfor (?:a |an |the |my )?((?:client|customer|project|team|sales|site|vendor|business|audit|onboarding|training|conference|offsite|travel|trip|demo|workshop|annual|quarterly)[\w\s-]{0,40}?)(?=$|[.,;!?]|\s+(?:on|at|yesterday|today|last|for|which|and|this|that|it|was|were|when|from|since)\b|\s+\d)", t, re.I)
    if m:
        phrase = re.sub(r"(?:\s+(?:of|on|at|in|for|to|with|from|the|a|an|and|by))+$", "", m.group(1).strip(" .!"), flags=re.I)
        return None if detect_category(phrase) else phrase      # "team lunch" describes the expense, not its purpose
    if pending:
        t = re.sub(r"^(?:it(?:'s| was| is)?|this was|the claim is|it's|its)\s+(?:for\s+)?(?:a |an |the )?", "", t, flags=re.I)
        t = re.sub(r"^for\s+(?:a |an |the )?", "", t, flags=re.I).strip(" .!")
        if len(t) >= 3:
            return t
    return None


def extract_slots(text: str, ctx: NLUContext) -> tuple[dict[str, Any], list[str]]:
    """Return (slots, errors). Only slots actually present in the text are returned."""
    slots: dict[str, Any] = {}
    errors: list[str] = []
    t = text

    # ---- identifiers ---------------------------------------------------------------
    m = _EMP_ID.search(t)
    if m:
        slots["employee_id"] = m.group(1).upper()
    m = _CLAIM_ID.search(t)
    if m and re.search(r"\bC-?\d", t, re.I):
        slots["claim_id"] = f"C-{int(m.group(1)):06d}"
    m = _PREAPPROVAL_ID.search(t)
    if m:
        slots["pre_approval_id"] = m.group(1).upper() if "-" in m.group(1) else "PA-" + m.group(1)[2:]
    ref = parse_receipt_ref(t)
    if ref:
        slots["receipt_ref"] = ref

    # "attach it to item 1": no file named, so reuse the last one the user mentioned
    if "receipt_ref" not in slots and ctx.last_receipt_ref and _ATTACH_IT.search(t) and not parse_amounts(t):
        slots["receipt_ref"] = ctx.last_receipt_ref
    if _THEN_SUBMIT.search(t):
        slots["then_submit"] = True

    # ---- explicit "don't have" statements ---------------------------------------------
    if "receipt_ref" not in slots and _NONE_RECEIPT.search(t):
        slots["receipt_ref"] = "NONE"
    if "pre_approval_id" not in slots and _NONE_PREAPPROVAL.search(t):
        slots["pre_approval_id"] = "NONE"
    if ctx.pending_slot in ("receipt_ref", "pre_approval_id") and ctx.pending_slot not in slots:
        if _NEGATIVE_REPLY.match(t.strip()):
            slots[ctx.pending_slot] = "NONE"
        elif _POSITIVE_REPLY.match(t.strip()):
            slots["said_yes_without_id"] = True

    # ---- category / flags ----------------------------------------------------------------
    cat = detect_category(t)
    if cat:
        slots["category"] = cat
    elif AMBIGUOUS_TRAVEL.search(strip_filenames(t)):
        slots["category_hint"] = "travel"
    if _NO_ALCOHOL.search(t):
        slots["alcohol"] = False
    elif _ALCOHOL.search(t):
        slots["alcohol"] = True
    if _NEW_ITEM_CUE.search(t):
        slots["new_item"] = True
    b = _BRANDS.search(t)
    if b:
        slots["merchant"] = b.group(1)

    # ---- amount / currency ---------------------------------------------------------------
    amounts = parse_amounts(t)
    if _UNSUPPORTED_CUR.search(t):                      # never silently treat "5000 yen" as rupees
        errors.append("unsupported_currency")
        amounts = []
    nights_from_count = parse_count(t, "night")
    if amounts:
        first = amounts[0]
        # "X not Y" / "X instead of Y" / "from Y to X": X is new, Y is old
        if len(amounts) >= 2:
            body = t[first.end:amounts[1].start]
            if re.search(r"\b(not|instead of|rather than|and not)\b", body, re.I):
                slots["old_amount"] = amounts[1].value
            elif re.search(r"\bfrom\b", t[:first.start], re.I) and re.search(r"\bto\b", body, re.I):
                first, slots["old_amount"] = amounts[1], amounts[0].value
        slots["amount"] = first.value
        if first.currency:
            slots["currency"] = first.currency
        if first.value <= 0:
            errors.append("amount_not_positive")
            slots.pop("amount")
    elif ctx.pending_slot == "nights":
        pass  # handled below
    elif re.search(r"\b(free|zero|nothing)\b", t, re.I) and ctx.pending_slot == "amount":
        errors.append("amount_not_positive")

    # ---- nights ---------------------------------------------------------------------------
    dp = parse_date(t, ctx.today)
    if nights_from_count:
        slots["nights"] = nights_from_count
    elif dp.nights:
        slots["nights"] = dp.nights
    elif ctx.pending_slot == "nights":
        mm = re.search(r"\b(\d+|" + "|".join(NUMBER_WORDS) + r")\b", t.lower())
        if mm:
            slots["nights"] = int(mm.group(1)) if mm.group(1).isdigit() else NUMBER_WORDS[mm.group(1)]
            slots.pop("amount", None)
    if "nights" in slots and slots["nights"] <= 0:
        errors.append("nights_not_positive")
        slots.pop("nights")
    if ctx.pending_slot == "nights" and "nights" in slots:
        slots.pop("amount", None)   # a bare "2" answers the nights question, not the amount

    # ---- date -------------------------------------------------------------------------------
    if dp.error:
        errors.append(dp.error)
    elif dp.value is not None:
        if dp.value > ctx.today:
            errors.append("date_in_future")
        else:
            slots["date"] = dp.value.isoformat()

    # ---- attendees / purpose ----------------------------------------------------------------
    att = extract_attendees(t, pending=ctx.pending_slot == "attendees")
    if att:
        slots["attendees"] = att
    elif ctx.pending_slot == "attendees":
        errors.append("attendees_names_needed")
    return slots, errors
