"""M4 - end-to-end scenario tests (the five required use cases + extras) and negative/edge inputs.

Every scenario is also replayed by scripts/run_transcripts.py to produce the report transcripts.
"""
import pytest

from app.schemas import Stage
from tests.conftest import Chat


# ================================================================ UC1 - simple compliant claim
def test_uc1_simple_claim_submitted(chat):
    chat.say("I took a taxi yesterday for Rs 2000, receipt R-1001, for a client visit")
    assert chat.state.stage == Stage.CONFIRMING and "[OK]" in chat.res.reply
    reply = chat.say("yes")
    assert chat.state.stage == Stage.SUBMITTED and "C-000001" in reply
    assert chat.m.tools.store.get_claim("C-000001")["status"] == "SUBMITTED"


# ================================================================ UC2 - missing information
def test_uc2_missing_information_collected_over_turns(chat):
    steps = ["I want to claim a hotel stay", "12000", "3-5 Dec", "R-2002", "client workshop in Pune"]
    for s in steps:
        chat.say(s)
    it = chat.state.claim.items[0]
    assert (it.category, it.amount, it.nights, it.receipt_ref) == ("lodging", 12000, 2, "R-2002")
    assert chat.state.stage == Stage.CONFIRMING and "approval" in chat.res.reply.lower()


# ================================================================ UC3 - user correction
def test_uc3_correction_reapplies_policy(chat):
    chat.say("taxi yesterday Rs 2000 receipt R-11 for client visit")
    assert chat.state.last_assessment.items[0].status.value == "OK"
    reply = chat.say("actually it was 3,500 not 2,000")
    a = chat.state.last_assessment
    assert a.items[0].status.value == "CAPPED" and a.items[0].reimbursable_inr == 3000
    assert "Updated item 1: amount: 2,000 -> 3,500" in reply and "§4.2" in reply


def test_uc3_category_and_date_corrections(chat):
    chat.say("meals 900 yesterday receipt R-3 for client visit")
    chat.say("change the date to 3 Dec")
    assert str(chat.state.claim.items[0].date) == "2026-12-03"
    chat.say("it was taxi not meals")
    assert chat.state.claim.items[0].category == "taxi"


# ================================================================ UC4 - missing documentation flagged
def test_uc4_missing_docs_flagged_then_attached(chat):
    for s in ["client dinner yesterday 8000", "Rahul Sharma and Meena Iyer", "no receipt", "annual client review"]:
        chat.say(s)
    a = chat.state.last_assessment
    assert a.status == "PENDING_DOCS" and a.items[0].missing_docs[0].code == "receipt"
    assert "§6.3" in chat.res.reply and "§6.1" in chat.res.reply        # missing receipt + over per-person cap
    chat.say("yes")
    assert chat.state.stage == Stage.PENDING_DOCS
    reply = chat.say("attach receipt R-9001 for the dinner")
    assert chat.state.stage == Stage.SUBMITTED and "All documents are in" in reply
    assert chat.m.tools.store.get_claim(chat.state.last_claim_id)["status"] == "SUBMITTED"


def test_uc4_status_lists_outstanding_documents(chat):
    for s in ["lodging 6000 for 1 night yesterday", "no receipt", "client visit", "yes"]:
        chat.say(s)
    reply = chat.say("what's the status of my claim?")
    assert "PENDING_DOCS" in reply and "itemised hotel invoice" in reply.lower() and "§2.2" in reply


# ================================================================ UC5 - policy Q&A with citation
@pytest.mark.parametrize("question,clause,fact", [
    ("what is the meal limit when travelling?", "§3.2", "1,500"),
    ("how many days do I have to submit a claim?", "§1.2", "30 days"),
    ("is alcohol reimbursable?", "§3.3", "never reimbursable"),
])
def test_uc5_policy_answers_are_cited_and_exact(chat, question, clause, fact):
    reply = chat.say(question)
    assert clause in chat.res.citations and f"[Policy {clause}]" in reply and fact in reply


def test_uc5_question_then_resume_claim(chat):
    chat.say("I had lunch yesterday")
    chat.say("what is the meal limit when travelling?")
    chat.say("600")
    assert chat.state.claim.items[0].amount == 600 and chat.state.pending_slot == "receipt_ref"


# ================================================================ extras: UC6 multi-item + FX, UC7 history
def test_uc6_multi_item_foreign_currency_total(chat):
    for s in ["taxi 450 yesterday", "R-70", "also a meal of 45 USD on 1 Dec", "R-71", "project travel"]:
        chat.say(s)
    a = chat.state.last_assessment
    usd = a.items[1]
    assert usd.fx_rate and usd.fx_rate_date.isoformat() == "2026-11-30" and usd.reimbursable_inr == 1500   # capped §3.2
    assert round(a.total_claimed_inr, 2) == round(450 + 45 * usd.fx_rate, 2)


def test_uc7_second_claim_after_submission_starts_fresh(chat):
    for s in ["taxi 450 yesterday", "no receipt", "client visit", "yes"]:
        chat.say(s)
    chat.say("meals 300 today")
    assert chat.state.claim.claim_id is None and len(chat.state.claim.items) == 1
    assert chat.state.last_claim_id == "C-000001"


# ================================================================ negative / edge inputs
def test_neg_nonpositive_amount_rejected_with_explanation(chat):
    chat.say("I had lunch yesterday")
    reply = chat.say("-500")
    assert "greater than zero" in reply and chat.state.claim.items[0].amount is None
    assert chat.state.pending_slot == "amount"


def test_neg_future_date_rejected(chat):
    reply = chat.say("taxi 500 on 30 Dec")
    assert "in the future" in reply and chat.state.claim.items[0].date is None


def test_neg_expired_expense_rejected_by_policy(chat):
    chat.say("taxi 500 on 1 Oct 2026 receipt R-4 for client visit")
    a = chat.state.last_assessment
    assert a.status == "NOT_REIMBURSABLE" and a.items[0].issues[0].code == "EXPIRED"
    assert "§1.2" in chat.res.reply
    assert "None of these items is reimbursable" in chat.res.reply
    chat.say("yes")                                            # cannot be submitted
    assert chat.state.stage == Stage.CONFIRMING and chat.state.claim.claim_id is None


def test_neg_unsupported_currency_is_not_treated_as_rupees(chat):
    reply = chat.say("taxi 5000 yen yesterday")
    assert "can only convert" in reply and chat.state.claim.items[0].amount is None


def test_neg_alcohol_rejected_then_food_only_correction_accepted(chat):
    chat.say("dinner 1400 yesterday with wine receipt R-8 for team offsite")
    assert chat.state.last_assessment.items[0].status.value == "REJECTED" and "§3.3" in chat.res.reply
    chat.say("make it 900, food only")
    assert chat.state.last_assessment.items[0].status.value == "OK"
    assert "alcohol" not in chat.state.claim.items[0].flags


def test_neg_empty_and_offtopic_messages(chat):
    assert "didn't catch anything" in chat.say("   ")
    assert "only help with expense claims" in chat.say("tell me a joke about cats")


def test_neg_attach_without_valid_reference_is_refused(chat):
    for s in ["lodging 6000 for 1 night yesterday", "no receipt", "client visit", "yes"]:
        chat.say(s)
    assert "receipt number or file name" in chat.say("attach receipt xyz")           # NLU: no usable reference
    bad = chat.m.tools.attach_receipt(chat.state.last_claim_id, "xyz")                # tool layer validates too
    assert bad == {"ok": False, "error": "invalid_receipt_ref"}
    assert chat.m.tools.get_claim_status(chat.state.last_claim_id)["status"] == "PENDING_DOCS"
