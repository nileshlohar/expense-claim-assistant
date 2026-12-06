"""M2 - dialogue manager: slot filling, context carry-over, corrections, retries, persistence, memory."""
from app.backend.claims_store import Database
from app.config import MAX_RETRIES_PER_SLOT
from app.factory import build_manager
from app.schemas import Stage
from tests.conftest import Chat


def test_asks_for_missing_slots_one_at_a_time_in_policy_order(chat):
    chat.say("I want to claim a hotel stay")
    assert chat.state.pending_slot == "amount"
    chat.say("12000")
    assert chat.state.pending_slot == "date"
    chat.say("last friday")
    assert chat.state.pending_slot == "nights"          # lodging-specific slot (§5.2)
    chat.say("two")
    assert chat.state.pending_slot == "receipt_ref"
    chat.say("INV-9.pdf")
    assert chat.state.pending_slot == "purpose"


def test_context_carries_over_to_pronoun_correction(chat):
    chat.say("taxi 2000 yesterday receipt R-1 for client visit")
    reply = chat.say("make it 2400")                       # no item named: "it" == the active item
    assert chat.state.claim.items[0].amount == 2400 and "2,400" in reply


def test_short_reply_does_not_open_new_item(chat):
    chat.say("claim a hotel")
    chat.say("9000")
    assert len(chat.state.claim.items) == 1 and chat.state.claim.items[0].amount == 9000


def test_second_expense_is_a_new_item_and_total_accumulates(chat):
    chat.say("taxi 450 yesterday")
    chat.say("R-1")
    chat.say("also lunch 600 yesterday")
    chat.say("R-2")
    reply = chat.say("client visit")
    assert len(chat.state.claim.items) == 2 and "Total claimed ₹1,050" in reply


def test_correction_by_old_amount_targets_right_item(chat):
    for m in ["taxi 450 yesterday", "R-1", "also lunch 600 yesterday", "R-2", "client visit"]:
        chat.say(m)
    chat.say("actually the lunch was 700 not 600")
    assert [i.amount for i in chat.state.claim.items] == [450, 700]


def test_remove_item_and_recompute(chat):
    for m in ["taxi 450 yesterday", "R-1", "also lunch 600 yesterday", "R-2", "client visit"]:
        chat.say(m)
    reply = chat.say("remove the taxi")
    assert len(chat.state.claim.items) == 1 and "Total claimed ₹600" in reply


def test_policy_question_mid_claim_keeps_pending_slot(chat):
    chat.say("I had lunch yesterday")
    reply = chat.say("what is the meal limit when travelling?")
    assert "1,500" in reply and "[Policy §3.2]" in reply
    assert chat.state.pending_slot == "amount" and "Back to your claim" in reply
    assert chat.res.citations[0] == "§3.2"


def test_retry_limit_hands_off_to_finance_desk(chat):
    chat.say("I had lunch yesterday")                       # bot now waits for the amount
    for _ in range(MAX_RETRIES_PER_SLOT - 1):
        assert "Sorry" in chat.say("hmm not sure")
    reply = chat.say("dunno")
    assert "finance desk" in reply and chat.state.pending_slot is None


def test_unknown_employee_is_rejected_then_accepted():
    c = Chat(employee="E9999")
    reply = c.say("hello")
    assert "couldn't find employee ID E9999" in reply and c.state.employee_id is None
    c.say("E1003")
    assert c.state.employee_id == "E1003"


def test_bot_asks_for_employee_id_when_missing():
    c = Chat(employee=None)
    assert "employee ID" in c.say("hi")
    c.say("my id is E1002")
    assert c.state.employee_id == "E1002"


def test_cancel_clears_draft(chat):
    chat.say("taxi 450 yesterday")
    chat.say("reset")
    assert chat.state.claim.items == [] and chat.state.stage == Stage.GREETING


def test_session_survives_restart_via_sqlite(tmp_path):
    path = str(tmp_path / "bot.db")
    c1 = Chat(manager=build_manager(path))
    c1.say("taxi 450 yesterday")
    sid = c1.session
    c2 = Chat(manager=build_manager(path), employee=None, session=sid)   # brand-new process, same DB
    c2.say("no receipt")
    assert c2.state.claim.items[0].amount == 450 and c2.state.claim.items[0].receipt_ref == "NONE"


def test_long_term_memory_across_sessions():
    m = build_manager(":memory:")
    a = Chat(manager=m)
    for msg in ["taxi 450 yesterday", "no receipt", "client visit", "yes"]:
        a.say(msg)
    b = Chat(manager=m)                                       # new session, same employee
    assert "Welcome back, Asha" in b.say("hello") and "C-000001" in b.res.reply


def test_users_cannot_read_other_employees_claims():
    m = build_manager(":memory:")
    a = Chat(manager=m, employee="E1001")
    for msg in ["taxi 450 yesterday", "no receipt", "client visit", "yes"]:
        a.say(msg)
    b = Chat(manager=m, employee="E1002")
    assert "only show your own" in b.say("status of C-000001")


def test_too_long_input_is_refused_gracefully(chat):
    assert "too long" in chat.say("x" * 1500)
    assert chat.state.claim.items == []


# ================================================================ category handling (found by manual testing)
def test_train_ticket_is_a_supported_category_and_capped(chat):
    chat.say("train ticket 6000 yesterday receipt R-9 for client visit")
    item = chat.state.claim.items[0]
    assert item.category == "rail_bus"
    ia = chat.state.last_assessment.items[0]
    assert ia.reimbursable_inr == 5000 and ia.issues[0].section == "4.4"


def test_ambiguous_travel_word_gets_a_narrower_question_not_a_repeat(chat):
    reply = chat.say("I want to claim 1000 for a ticket yesterday")
    assert "flight" in reply and "train/bus/metro" in reply and "taxi" in reply
    assert chat.state.pending_slot == "category" and chat.state.retry_counts.get("category", 0) == 0
    chat.say("bus")
    assert chat.state.claim.items[0].category == "rail_bus" and chat.state.claim.items[0].amount == 1000


def test_category_question_wording_has_no_doubled_noun(chat):
    reply = chat.say("claim 1000 yesterday")
    assert "expense expense" not in reply and "this expense?" not in reply
    reply = chat.say("gym membership")
    assert "couldn't match that to a category" in reply and "expense expense" not in reply


def test_unknown_category_still_ends_in_handoff_after_retries(chat):
    chat.say("claim 1000 yesterday")
    for _ in range(MAX_RETRIES_PER_SLOT):
        reply = chat.say("gym membership")
    assert "finance desk" in reply


def test_attach_document_to_draft_item_before_submitting(chat):
    chat.say("train 1200 on 25 Nov for team meet")
    chat.say("no receipt")
    assert chat.state.last_assessment.items[0].status.value == "NEEDS_DOCS"
    reply = chat.say("add train.pdf doc")
    assert len(chat.state.claim.items) == 1 and chat.state.claim.items[0].receipt_ref == "train.pdf"
    assert "Attached train.pdf to item 1" in reply and chat.state.last_assessment.items[0].status.value == "OK"


# ================================================================ attaching documents in multi-item drafts (found by manual testing)
def _two_items_second_incomplete(chat):
    for m in ["train 1200 on 25 Nov for team meet", "no receipt", "also another train ticket"]:
        chat.say(m)
    assert chat.state.pending_slot == "amount" and chat.state.active_item_idx == 1


def test_attach_goes_to_the_complete_item_not_the_half_filled_active_one(chat):
    _two_items_second_incomplete(chat)
    reply = chat.say("I meant to attach train.pdf doc to my earlier claim")
    assert [i.receipt_ref for i in chat.state.claim.items] == ["train.pdf", None]
    assert "Attached train.pdf to item 1" in reply


def test_attaching_the_same_file_again_changes_nothing(chat):
    _two_items_second_incomplete(chat)
    chat.say("add train.pdf doc")
    reply = chat.say("for earlier train ticket claim add receipt as train.pdf")
    assert "already attached to item 1" in reply and [i.receipt_ref for i in chat.state.claim.items] == ["train.pdf", None]


def test_attach_it_with_typo_and_submit_is_blocked_by_incomplete_item(chat):
    _two_items_second_incomplete(chat)
    chat.say("add train.pdf doc")
    reply = chat.say("attch it to item 1 and submit")
    assert "can't submit yet" in reply and chat.state.stage != Stage.SUBMITTED and chat.state.claim.claim_id is None


def test_attach_and_submit_in_one_message_when_claim_is_complete(chat):
    chat.say("train 1200 on 25 Nov for team meet")
    chat.say("no receipt")
    chat.say("here is train.pdf")                                    # remembered, attached to the only item
    chat.say("remove the receipt")                                   # (no-op wording; keeps the file mentioned in memory)
    reply = chat.say("attach it to item 1 and submit")
    assert chat.state.stage == Stage.SUBMITTED and "submitted" in reply


def test_explicit_item_number_moves_a_file_between_items(chat):
    for m in ["train 1200 on 25 Nov for team meet", "R-1", "also taxi 400 on 26 Nov"]:
        chat.say(m)
    chat.say("attach X-9.pdf to item 2")
    reply = chat.say("attach X-9.pdf to item 1")
    assert "moved from item 2" in reply and chat.state.claim.items[0].receipt_ref == "X-9.pdf" and chat.state.claim.items[1].receipt_ref is None


def test_unanswered_item_offers_a_way_out(chat):
    _two_items_second_incomplete(chat)
    reply = chat.say("hmm")
    assert "remove item 2" in reply


def test_new_expense_after_submission_is_not_mistaken_for_a_receipt_attachment(chat):
    chat.say("taxi 450 yesterday receipt R-1 for client visit")
    chat.say("yes")
    assert chat.state.stage == Stage.SUBMITTED
    reply = chat.say("add another for train ticket to Mumbai of 1350 for conference this was on 22nd Nov")
    assert "waiting for a receipt" not in reply
    item = chat.state.claim.items[0]
    assert (item.category, item.amount, str(item.date)) == ("rail_bus", 1350, "2026-11-22") and chat.state.claim.purpose == "conference"
