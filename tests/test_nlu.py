"""M1 - NLU: preprocessing, slot extraction, intent classification, LLM fallback (with a stub model)."""
from datetime import date

import pytest

from app.nlu.context import NLUContext
from app.nlu.llm_client import NullClient, parse_json_object
from app.nlu.pipeline import NLU
from app.nlu.preprocess import normalize, parse_amounts, parse_date

TODAY = date(2026, 12, 5)  # a Saturday


def parse(text, **ctx):
    return NLU().parse(text, NLUContext(today=TODAY, **ctx))


# ----------------------------------------------------------------------------- preprocessing
@pytest.mark.parametrize("text,value,cur", [
    ("taxi ₹2,400", 2400, "INR"), ("Rs.2000 for cab", 2000, "INR"), ("2.4k", 2400, None),
    ("$45 lunch", 45, "USD"), ("100 usd", 100, "USD"), ("1,00,000 rupees", 100000, "INR"), ("-500", -500, None),
])
def test_amount_parsing(text, value, cur):
    a = parse_amounts(text)[0]
    assert a.value == value and a.currency == cur


def test_ids_dates_and_counts_are_not_amounts():
    assert parse_amounts("E1001 R-1042 C-000012") == []
    assert [a.value for a in parse_amounts("hotel 12000 for 2 nights from 3-5 Dec")] == [12000]


@pytest.mark.parametrize("text,expected", [
    ("yesterday", date(2026, 12, 4)), ("today", TODAY), ("3 days ago", date(2026, 12, 2)),
    ("last friday", date(2026, 12, 4)), ("12 Nov", date(2026, 11, 12)), ("2026-11-20", date(2026, 11, 20)),
    ("12/11/2026", date(2026, 11, 12)), ("Nov 3rd", date(2026, 11, 3)),
])
def test_date_parsing(text, expected):
    assert parse_date(text, TODAY).value == expected


def test_date_range_gives_nights_and_invalid_dates_flagged():
    r = parse_date("3-5 Dec", TODAY)
    assert r.value == date(2026, 12, 3) and r.nights == 2
    assert parse_date("31 Feb", TODAY).error == "date_invalid"


def test_normalize_unifies_quotes_and_spaces():
    assert normalize("  it’s   2,400 –  not 2,000 ") == "it's 2,400 - not 2,000"


# ----------------------------------------------------------------------------- slots + intents
def test_full_expense_in_one_message():
    r = parse("I took a taxi yesterday for Rs 2000, receipt R-1001, for a client visit")
    assert r.intent == "start_claim"
    assert r.slots["category"] == "taxi" and r.slots["amount"] == 2000 and r.slots["date"] == "2026-12-04"
    assert r.slots["receipt_ref"] == "R-1001" and r.slots["purpose"] == "client visit"


def test_short_reply_fills_pending_slot():
    assert parse("12000", pending_slot="amount", has_items=True).slots["amount"] == 12000
    r = parse("2", pending_slot="nights", has_items=True)
    assert r.slots == {"nights": 2}


def test_no_receipt_variants():
    assert parse("no", pending_slot="receipt_ref", has_items=True).slots["receipt_ref"] == "NONE"
    assert parse("I don't have the receipt", has_items=True).slots["receipt_ref"] == "NONE"


def test_correction_extracts_new_and_old_amount():
    r = parse("actually it was 2,400 not 2,000", has_items=True)
    assert r.intent == "correct" and r.slots["amount"] == 2400 and r.slots["target"] == {"old_amount": 2000}


def test_category_correction_separates_target_from_new_value():
    r = parse("it was lodging not meals", has_items=True)
    assert r.intent == "correct" and r.slots["category"] == "lodging" and r.slots["target"]["category"] == "meals"
    r = parse("change the taxi to 2400", has_items=True)
    assert r.slots["amount"] == 2400 and r.slots["target"]["category"] == "taxi" and "category" not in r.slots


def test_remove_by_category_and_index():
    assert parse("remove the taxi", has_items=True).slots["target"] == {"category": "taxi"}
    r = parse("delete item 2", has_items=True)
    assert r.intent == "remove_item" and r.slots["target"] == {"index": 1}


def test_policy_question_routed_not_treated_as_expense():
    r = parse("What is the meal limit when travelling?")
    assert r.intent == "ask_policy"


def test_attendees_and_purpose_free_text():
    assert parse("Rahul Sharma and Meena Iyer", pending_slot="attendees", has_items=True).slots["attendees"] == ["Rahul Sharma", "Meena Iyer"]
    r = parse("client workshop in Pune", pending_slot="purpose", has_items=True)
    assert r.slots["purpose"] == "client workshop in Pune" and "category" not in r.slots   # not a new 'training' expense


def test_alcohol_flag_and_exclusion():
    assert parse("dinner 1200 with wine").slots["alcohol"] is True
    assert parse("food only, no alcohol, 900", has_items=True).slots["alcohol"] is False


def test_greeting_status_and_small_talk():
    assert parse("hello").intent == "greet"
    r = parse("status of C-12")
    assert r.intent == "check_status" and r.slots["claim_id"] == "C-000012"
    assert parse("what's the weather like?").intent == "out_of_scope"


# ----------------------------------------------------------------------------- extraction errors
@pytest.mark.parametrize("text,error", [
    ("-500", "amount_not_positive"), ("taxi on 30 Dec", "date_in_future"),
    ("taxi 5000 yen", "unsupported_currency"), ("taxi 500 on 31 Feb", "date_invalid"),
])
def test_bad_values_produce_errors_not_slots(text, error):
    r = parse(text, pending_slot="amount", has_items=True)
    assert error in r.errors


def test_unsupported_currency_never_becomes_inr():
    assert "amount" not in parse("taxi 5000 yen").slots


# ----------------------------------------------------------------------------- LLM fallback
class StubLLM:
    name, available, last_latency_ms = "stub", True, 0.0

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def generate(self, system, user, max_tokens=256):
        self.calls += 1
        return self.reply


def test_llm_fills_gaps_but_rules_win():
    llm = StubLLM('Sure! {"intent": "start_claim", "category": "taxi", "amount": 450, "date": "2026-12-04", "currency": "INR"}')
    r = NLU(llm).parse("the ride to the airport cost four hundred fifty yesterday evening", NLUContext(today=TODAY))
    assert r.source == "rules+llm" and r.slots["amount"] == 450 and r.slots["category"] == "taxi"
    # rules already found an amount -> LLM value must not override it
    llm2 = StubLLM('{"intent": "start_claim", "amount": 999}')
    r2 = NLU(llm2).parse("blah blah the thing was 500 rupees somehow", NLUContext(today=TODAY))
    assert r2.slots.get("amount") == 500


def test_llm_output_is_validated():
    llm = StubLLM('{"intent": "start_claim", "category": "spaceship", "amount": -5, "date": "2030-01-01"}')
    r = NLU(llm).parse("some long confusing sentence about a purchase last time", NLUContext(today=TODAY))
    assert "category" not in r.slots and "amount" not in r.slots and "date" not in r.slots
    assert "amount_not_positive" in r.errors and "date_in_future" in r.errors


def test_llm_not_called_when_rules_are_confident():
    llm = StubLLM("{}")
    NLU(llm).parse("taxi 450 yesterday", NLUContext(today=TODAY))
    assert llm.calls == 0


def test_broken_llm_reply_falls_back_to_rules():
    r = NLU(StubLLM("not json at all")).parse("hmm what is this thing about stuff", NLUContext(today=TODAY))
    assert r.intent == "out_of_scope" and r.source == "rules"


def test_parse_json_object_handles_fences():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object(None) is None and parse_json_object("no braces") is None


def test_null_client_is_unavailable():
    assert NullClient().available is False and NullClient().generate("s", "u") is None


# ----------------------------------------------------------------------------- regressions found while testing with the real LLM
@pytest.mark.parametrize("text", ["how long do I have to submit a claim?", "can I expense a beer with dinner?",
                                  "can I get reimbursed for a gym membership?"])
def test_policy_questions_phrased_with_claim_words_are_not_claims(text):
    assert parse(text).intent == "ask_policy"


def test_ordinal_day_without_month_means_most_recent_such_day():
    assert parse_date("on the 3rd", TODAY).value == date(2026, 12, 3)
    assert parse_date("on the 20th", TODAY).value == date(2026, 11, 20)      # 20th has not happened yet this month


class _StubLLM:
    name, available, last_latency_ms = "stub", True, 0.0

    def __init__(self, reply):
        self.reply = reply

    def generate(self, system, user, max_tokens=256):
        return self.reply


@pytest.mark.parametrize("llm_intent", ["confirm_yes", "submit", "cancel", "greet"])
def test_llm_cannot_relabel_a_turn_as_a_control_intent(llm_intent):
    r = NLU(_StubLLM('{"intent": "%s"}' % llm_intent)).parse("tell me a joke about cats", NLUContext(today=TODAY))
    assert r.intent == "out_of_scope"


def test_llm_may_relabel_low_confidence_turn_with_content_intent():
    r = NLU(_StubLLM('{"intent": "start_claim", "category": "taxi", "amount": 450}')).parse(
        "tell me a joke about cats", NLUContext(today=TODAY))
    assert r.intent == "start_claim" and r.slots["amount"] == 450


def test_llm_cannot_flip_an_expense_statement_into_a_correction_on_an_empty_claim():
    llm = _StubLLM('{"intent": "correct", "category": "taxi", "amount": 1200, "date": "2026-12-04"}')
    r = NLU(llm).parse("spent twelve hundred on an ola ride yesterday", NLUContext(today=TODAY))   # spelled number -> LLM consulted
    assert r.intent in ("start_claim", "provide_info") and r.slots["amount"] == 1200


def test_llm_invented_category_and_nights_are_dropped_on_corrections():
    llm = _StubLLM('{"intent": "correct", "category": "lodging", "amount": 1500, "nights": 1}')
    r = NLU(llm).parse("scratch that, make the amount fifteen hundred", NLUContext(today=TODAY, has_items=True))
    assert r.intent == "correct" and r.slots["amount"] == 1500 and "category" not in r.slots and "nights" not in r.slots


@pytest.mark.parametrize("text", ["what's the deadline for sending in my bills", "is there a ceiling on what I can put down for a hotel room"])
def test_questions_are_not_mistaken_for_receipts_or_claims(text):
    assert parse(text).intent == "ask_policy"


# ----------------------------------------------------------------------------- found by manual testing: file names and attach phrasing
@pytest.mark.parametrize("text,ref", [("add train.pdf doc", "train.pdf"), ("I meant to attach train.pdf doc to my earlier claim", "train.pdf"),
                                      ("upload taxi.png", "taxi.png"), ("attach the hotel invoice INV-7.pdf", "INV-7.pdf")])
def test_attaching_a_document_is_not_a_new_expense(text, ref):
    r = parse(text, has_items=True)
    assert r.intent == "attach_receipt" and r.slots["receipt_ref"] == ref and "category" not in r.slots


def test_file_names_do_not_set_the_category():
    assert "category" not in parse("here is train.pdf").slots


def test_purpose_has_no_dangling_connector_word():
    assert parse("train 1200 on 25 Nov for team meet of 25 nov").slots["purpose"] == "team meet"


# ----------------------------------------------------------------------------- typos, "it" references, compound commands
from app.nlu.preprocess import fix_typos  # noqa: E402


def test_typo_correction_is_conservative():
    assert fix_typos("attch it to item 1 and submt") == "attach it to item 1 and submit"
    assert fix_typos("Rahul Sharma and Meena Iyer") == "Rahul Sharma and Meena Iyer"        # names untouched
    assert fix_typos("remote work") == "remote work"


def test_attach_it_reuses_the_last_file_mentioned():
    r = parse("attch it to item 1 and submit", has_items=True, last_receipt_ref="train.pdf")
    assert r.intent == "attach_receipt" and r.slots["receipt_ref"] == "train.pdf"
    assert r.slots["target"] == {"index": 0} and r.slots["then_submit"] is True


def test_attach_it_without_any_file_still_routes_to_attach():
    r = parse("attach it to item 1", has_items=True)
    assert r.intent == "attach_receipt" and "receipt_ref" not in r.slots


# ----------------------------------------------------------------------------- regression: "add another ... ticket" is an expense, not an attachment
SENTENCE = "add another for train ticket to Mumbai of 1350 for conference this was on 22nd Nov"


@pytest.mark.parametrize("ctx", [dict(), dict(has_items=True, last_receipt_ref="R-1", stage="SUBMITTED")])
def test_add_another_train_ticket_expense_is_not_an_attachment(ctx):
    r = parse(SENTENCE, **ctx)
    assert r.intent in ("start_claim", "provide_info")
    assert r.slots["category"] == "rail_bus" and r.slots["amount"] == 1350 and r.slots["date"] == "2026-11-22"
    assert r.slots["purpose"] == "conference" and "receipt_ref" not in slots_of(r)


def slots_of(r):
    return r.slots


def test_pronoun_this_in_a_sentence_does_not_trigger_receipt_reuse():
    assert "receipt_ref" not in parse("lunch 600 yesterday, this was for the offsite", last_receipt_ref="R-9").slots
