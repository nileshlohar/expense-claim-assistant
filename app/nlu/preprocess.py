"""Input preprocessing (module M1): text normalisation, amount/currency parsing, date parsing.

Everything here is deterministic and unit-tested. Dates are resolved against an explicit ``today`` so
relative expressions ("yesterday", "last Friday") are reproducible.
"""
from __future__ import annotations

import re
import difflib
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_RE = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
            "mon": 0, "tue": 1, "tues": 1, "wed": 2, "thu": 3, "thur": 3, "thurs": 3, "fri": 4, "sat": 5, "sun": 6}
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}

CURRENCY_WORDS = {
    "₹": "INR", "rs": "INR", "inr": "INR", "rupee": "INR", "rupees": "INR",
    "$": "USD", "usd": "USD", "dollar": "USD", "dollars": "USD", "bucks": "USD",
    "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR",
    "£": "GBP", "gbp": "GBP", "pound": "GBP", "pounds": "GBP",
    "aed": "AED", "dirham": "AED", "dirhams": "AED",
    "sgd": "SGD",
}

_NUM = r"(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?"
_CUR_PREFIX = r"(?:₹|rs\.?|inr|\$|usd|€|eur|£|gbp|aed|sgd)"
_CUR_SUFFIX = r"(?:rs\.?|rupees?|inr|usd|dollars?|bucks|eur|euros?|gbp|pounds?|aed|dirhams?|sgd)"

_ID_RE = re.compile(r"\b(?:E\d{3,5}|C-?\d{3,}|R(?:-\d+|\d{2,})|PA-?\d+|INV-?\d+)\b", re.I)
_DATE_SPANS = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s*(?:-|–|to|till|until)\s*\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH_RE}\b(?:\s+\d{{4}}\b)?", re.I),
    re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RE}\b(?:,?\s+\d{{4}}\b)?", re.I),
    re.compile(rf"\b{_MONTH_RE}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s+\d{{4}}\b)?", re.I),
    re.compile(r"\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b"),
    re.compile(r"\b\d+\s+days?\s+ago\b", re.I),
]
_ITEM_REF = re.compile(r"\b(?:item|expense|entry|line)\s*#?\s*\d+\b", re.I)
_COUNT_SPAN = re.compile(r"\b\d+\s*(?:nights?|days?|people|persons?|guests?|pax|attendees?|clients?|colleagues?|members?|rooms?)\b", re.I)


def normalize(text: str) -> str:
    """NFKC-normalise, unify quotes/dashes, collapse whitespace."""
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", t).strip()


# Command/category words a user may mistype. Only all-lowercase tokens are corrected, so capitalised names are never touched.
_VOCAB = ["attach", "attached", "receipt", "receipts", "invoice", "upload", "document", "submit", "yesterday", "today", "hotel", "lodging",
          "flight", "taxi", "dinner", "lunch", "breakfast", "remove", "delete", "status", "summary", "cancel", "correction", "meeting",
          "internet", "training", "ticket", "train", "claim", "expense", "reimburse", "amount"]


def fix_typos(text: str) -> str:
    """'attch it to item 1 and submt' -> 'attach it to item 1 and submit' (difflib, conservative cutoff)."""
    def fix(m: re.Match) -> str:
        w = m.group(0)
        if len(w) < 5 or not w.islower() or w in _VOCAB:
            return w
        close = difflib.get_close_matches(w, _VOCAB, n=1, cutoff=0.84)
        return close[0] if close else w
    return re.sub(r"[A-Za-z]+", fix, text)


def _mask(text: str, patterns) -> str:
    for p in patterns:
        text = p.sub(lambda m: " " * len(m.group(0)), text)
    return text


# ------------------------------------------------------------------------------ amounts
@dataclass
class AmountMention:
    value: float
    currency: Optional[str]
    start: int
    end: int


def _to_value(num: str, k: Optional[str]) -> float:
    v = float(num.replace(",", ""))
    return v * 1000 if k else v


def parse_amounts(text: str) -> list[AmountMention]:
    """All monetary amounts in order of appearance. Ids, dates and counts ("2 nights") are ignored."""
    masked = _mask(text, [_ID_RE, _ITEM_REF, *_DATE_SPANS, _COUNT_SPAN])
    found: list[AmountMention] = []
    taken: list[tuple[int, int]] = []

    def free(s: int, e: int) -> bool:
        return all(e <= a or s >= b for a, b in taken)

    prefix = re.compile(rf"(?P<neg>-|minus\s+)?\s*(?P<cur>{_CUR_PREFIX})\s*(?P<num>{_NUM})\s*(?P<k>k\b)?", re.I)
    suffix = re.compile(rf"(?P<neg>-|minus\s+)?(?P<num>{_NUM})\s*(?P<k>k\b)?\s*(?P<cur>{_CUR_SUFFIX})(?![a-z])", re.I)
    bare = re.compile(rf"(?<![\w/.:-])(?P<neg>-|minus\s+)?(?P<num>{_NUM})\s*(?P<k>k\b)?(?![\w/:])", re.I)

    for pat in (prefix, suffix, bare):
        for m in pat.finditer(masked):
            if not free(m.start(), m.end()):
                continue
            cur = None
            if "cur" in pat.groupindex:
                cur = CURRENCY_WORDS.get(m.group("cur").lower().rstrip("."))
            val = _to_value(m.group("num"), m.group("k"))
            if m.group("neg"):
                val = -val
            found.append(AmountMention(val, cur, m.start(), m.end()))
            taken.append((m.start(), m.end()))
    return sorted(found, key=lambda a: a.start)


# ------------------------------------------------------------------------------ dates
@dataclass
class DateParse:
    value: Optional[date] = None
    nights: Optional[int] = None     # derived from ranges such as "3-5 Dec"
    error: Optional[str] = None      # date_invalid | date_in_future
    explicit_year: bool = False


def _month(s: str) -> int:
    return MONTHS[s.lower()[:3]]


def _build(day: int, month: int, year: Optional[int], today: date) -> DateParse:
    explicit = year is not None
    if year is not None and year < 100:
        year += 2000
    y = year or today.year
    try:
        d = date(y, month, day)
    except ValueError:
        return DateParse(error="date_invalid")
    if not explicit and (d - today).days > 180:      # "28 Dec" said in January means last December
        d = date(y - 1, month, day)
    return DateParse(value=d, explicit_year=explicit)


def parse_date(text: str, today: date) -> DateParse:
    """Resolve the first date expression in ``text`` (day-first for numeric dates)."""
    t = text.lower()

    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t)
    if m:
        return _build(int(m.group(3)), int(m.group(2)), int(m.group(1)), today)

    m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:-|to|till|until)\s*(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_RE})\b(?:\s+(\d{{4}})\b)?", t)
    if m:
        res = _build(int(m.group(1)), _month(m.group(3)), int(m.group(4)) if m.group(4) else None, today)
        end = int(m.group(2))
        if res.value and end > res.value.day:
            res.nights = end - res.value.day
        return res

    m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_RE})\b(?:,?\s+(\d{{4}})\b)?", t)
    if m:
        return _build(int(m.group(1)), _month(m.group(2)), int(m.group(3)) if m.group(3) else None, today)

    m = re.search(rf"\b({_MONTH_RE})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}})\b)?", t)
    if m:
        return _build(int(m.group(2)), _month(m.group(1)), int(m.group(3)) if m.group(3) else None, today)

    # "on the 3rd" -> the most recent such day of the month (this month if already reached, else last month)
    m = re.search(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", t)
    if m:
        day = int(m.group(1))
        month, year = (today.month, today.year) if day <= today.day else \
            ((today.month - 1, today.year) if today.month > 1 else (12, today.year - 1))
        return _build(day, month, year, today)

    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", t)
    if m:
        return _build(int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None, today)

    if re.search(r"\bday before yesterday\b", t):
        return DateParse(value=today - timedelta(days=2))
    if re.search(r"\b(yesterday|last night)\b", t):
        return DateParse(value=today - timedelta(days=1))
    if re.search(r"\btoday\b|\btonight\b|\bthis (morning|afternoon|evening)\b", t):
        return DateParse(value=today)
    m = re.search(r"\b(\d+)\s+days?\s+ago\b", t)
    if m:
        return DateParse(value=today - timedelta(days=int(m.group(1))))
    if re.search(r"\blast week\b|\ba week ago\b", t):
        return DateParse(value=today - timedelta(days=7))
    m = re.search(r"\b(last|this|on)?\s*(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", t)
    if m:
        wd = WEEKDAYS[m.group(2)]
        delta = (today.weekday() - wd) % 7
        if m.group(1) == "last" and delta == 0:
            delta = 7
        return DateParse(value=today - timedelta(days=delta))
    return DateParse()


def parse_count(text: str, noun: str) -> Optional[int]:
    """'2 nights' / 'two nights' -> 2."""
    m = re.search(rf"\b(\d+|{'|'.join(NUMBER_WORDS)})\s*-?\s*{noun}s?\b", text.lower())
    if not m:
        return None
    tok = m.group(1)
    return int(tok) if tok.isdigit() else NUMBER_WORDS[tok]
