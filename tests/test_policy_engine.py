"""M3 - deterministic policy engine tests (expected vs actual is reported in docs/test_report.md)."""
from datetime import date, timedelta

import pytest

from app.schemas import ClaimDraft, ItemStatus, LineItem

TODAY = date(2026, 12, 5)


def claim(*items, purpose="Client visit"):
    return ClaimDraft(employee_id="E1001", purpose=purpose, items=list(items))


def item(category, amount, days_ago=1, **kw):
    return LineItem(category=category, amount=amount, date=TODAY - timedelta(days=days_ago), **kw)


def assess(engine, c, grade="G3", **kw):
    return engine.assess_claim(c, grade=grade, today=TODAY, **kw)


def test_compliant_taxi_is_ok(engine):
    a = assess(engine, claim(item("taxi", 2000, receipt_ref="R-1001")))
    r = a.items[0]
    assert r.status == ItemStatus.OK and r.reimbursable_inr == 2000 and a.status == "READY"


def test_taxi_over_cap_is_capped_with_citation(engine):
    r = assess(engine, claim(item("taxi", 3500, receipt_ref="R-1001"))).items[0]
    assert r.status == ItemStatus.CAPPED and r.reimbursable_inr == 3000
    assert r.issues[0].code == "OVER_CAP" and r.issues[0].section == "4.2"


def test_small_amount_needs_no_receipt(engine):
    r = assess(engine, claim(item("meals", 400))).items[0]
    assert r.status == ItemStatus.OK and not r.missing_docs          # §2.1 self-declaration


def test_receipt_required_above_500(engine):
    a = assess(engine, claim(item("meals", 900)))
    assert a.items[0].status == ItemStatus.NEEDS_DOCS and a.items[0].missing_docs[0].code == "receipt"
    assert a.status == "PENDING_DOCS"


def test_lodging_cap_depends_on_grade_and_nights(engine):
    c = claim(item("lodging", 15000, nights=2, receipt_ref="INV-9.pdf"))
    assert assess(engine, c, grade="G3").items[0].reimbursable_inr == 12000     # 6000 x 2
    assert assess(engine, c, grade="G4").items[0].status == ItemStatus.OK       # 9000 x 2


def test_lodging_always_needs_invoice(engine):
    r = assess(engine, claim(item("lodging", 1000, nights=1))).items[0]
    assert r.status == ItemStatus.NEEDS_DOCS and r.missing_docs[0].section == "2.2"


def test_client_entertainment_requires_attendees_and_receipt(engine):
    r = assess(engine, claim(item("client_entertainment", 6000))).items[0]
    codes = {d.code for d in r.missing_docs}
    assert r.status == ItemStatus.NEEDS_DOCS and {"receipt", "attendees"} <= codes


def test_client_entertainment_cap_counts_employee_plus_attendees(engine):
    r = assess(engine, claim(item("client_entertainment", 9000, attendees=["Rahul", "Meena"], receipt_ref="R-77"))).items[0]
    assert r.reimbursable_inr == 7500 and r.status == ItemStatus.CAPPED         # 2500 x 3 people


def test_expired_item_rejected(engine):
    r = assess(engine, claim(item("taxi", 500, days_ago=45))).items[0]
    assert r.status == ItemStatus.REJECTED and r.issues[0].code == "EXPIRED" and r.reimbursable_inr == 0


def test_future_date_rejected(engine):
    r = assess(engine, claim(item("taxi", 500, days_ago=-3))).items[0]
    assert r.issues[0].code == "FUTURE_DATE"


def test_alcohol_rejected(engine):
    r = assess(engine, claim(item("meals", 1200, flags=["alcohol"], receipt_ref="R-5"))).items[0]
    assert r.status == ItemStatus.REJECTED and r.issues[0].section == "3.3"


def test_foreign_currency_uses_dated_rate(engine):
    r = assess(engine, claim(item("meals", 20, currency="USD", receipt_ref="R-9"))).items[0]
    assert r.fx_rate and 80 < r.fx_rate < 87 and r.fx_rate_date <= TODAY
    assert abs(r.claimed_inr - 20 * r.fx_rate) < 0.01


def test_training_needs_preapproval(engine):
    r = assess(engine, claim(item("training", 12000, receipt_ref="R-3"))).items[0]
    assert r.status == ItemStatus.NEEDS_DOCS and r.missing_docs[0].code == "pre_approval"
    ok = assess(engine, claim(item("training", 12000, receipt_ref="R-3", pre_approval_id="PA-77"))).items[0]
    assert ok.status == ItemStatus.OK


def test_duplicate_items_flagged(engine):
    a = assess(engine, claim(item("taxi", 800, merchant="Uber", receipt_ref="R-1"), item("taxi", 800, merchant="Uber", receipt_ref="R-2")))
    assert a.items[1].issues[-1].code == "DUPLICATE" and a.items[1].reimbursable_inr == 0


def test_approval_tier_by_claim_total(engine):
    small = claim(item("taxi", 2000, receipt_ref="R-1"))
    medium = claim(item("air_travel", 12000, receipt_ref="R-2"))
    large = claim(item("air_travel", 15000, receipt_ref="R-3"), item("air_travel", 15000, days_ago=2, receipt_ref="R-4"))
    assert assess(engine, small).approval_tier == "Line manager (auto-approve)"
    assert assess(engine, medium).approval_tier == "Line manager approval"
    assert assess(engine, large).approval_tier == "Line manager + Finance approval"        # 30,000 total (§10.3)


def test_required_slots_ordering(engine):
    assert engine.required_slots(LineItem()) == ["category"]
    assert engine.required_slots(LineItem(category="lodging", amount=9000, date=TODAY)) == ["amount", "date", "nights", "receipt_ref"]
    assert "attendees" in engine.required_slots(LineItem(category="client_entertainment"))


def test_missing_claim_purpose_is_flagged(engine):
    a = assess(engine, claim(item("meals", 300), purpose=None))
    assert a.claim_missing_docs[0].code == "purpose" and a.status == "PENDING_DOCS"


def test_train_bus_metro_cap_and_receipt_rule(engine):
    r = assess(engine, claim(item("rail_bus", 6000, receipt_ref="R-1"))).items[0]
    assert r.status == ItemStatus.CAPPED and r.reimbursable_inr == 5000 and r.issues[0].section == "4.4"
    assert assess(engine, claim(item("rail_bus", 400))).items[0].status == ItemStatus.OK                 # <= 500: no receipt (§2.1/§4.4)
    assert assess(engine, claim(item("rail_bus", 900))).items[0].status == ItemStatus.NEEDS_DOCS
