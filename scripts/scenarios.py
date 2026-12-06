"""Scripted end-to-end conversations shared by transcripts (docs/transcripts/) and evaluation (task success).

Each scenario runs against a fresh in-memory ClaimBot, with "today" pinned to 2026-12-05 so every run is identical.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

os.environ.setdefault("CLAIMBOT_TODAY", "2026-12-05")


@dataclass
class Scenario:
    id: str
    title: str
    purpose: str                       # what the scenario demonstrates (used in the report)
    turns: list[str]
    employee: str = "E1001"
    expect: dict = field(default_factory=dict)   # stage, claim_status, n_items, reimbursable, cited, reply_contains


SCENARIOS: list[Scenario] = [
    Scenario("UC1", "Simple compliant claim", "All details in one message; policy passes; submit.",
             ["I took a taxi yesterday for Rs 2000, receipt R-1001, for a client visit", "yes"],
             expect={"stage": "SUBMITTED", "claim_status": "SUBMITTED", "n_items": 1, "reimbursable": 2000}),
    Scenario("UC2", "Missing information collected over several turns",
             "Bot asks for each missing slot; short replies fill the pending slot; date range gives nights.",
             ["I want to claim a hotel stay", "12000", "3-5 Dec", "R-2002", "client workshop in Pune", "yes"],
             expect={"stage": "SUBMITTED", "n_items": 1, "reimbursable": 12000}),
    Scenario("UC3", "User correction re-applies the policy",
             "'actually it was 3,500 not 2,000' updates the right item; the cap in §4.2 is applied.",
             ["taxi yesterday Rs 2000 receipt R-11 for client visit", "actually it was 3,500 not 2,000", "yes"],
             expect={"stage": "SUBMITTED", "n_items": 1, "reimbursable": 3000, "reply_contains": ["§4.2"]}),
    Scenario("UC4", "Missing documentation flagged, then attached",
             "Client dinner without receipt: findings with citations, PENDING_DOCS, later receipt attached.",
             ["client dinner yesterday 8000", "Rahul Sharma and Meena Iyer", "no receipt", "annual client review", "yes",
              "attach receipt R-9001 for the dinner"],
             expect={"stage": "SUBMITTED", "claim_status": "SUBMITTED", "reply_contains": ["All documents are in"]}),
    Scenario("UC5", "Policy question with citation, then resume the claim",
             "Mid-claim question is answered from the policy with [Policy §3.2]; the claim flow resumes.",
             ["I had lunch yesterday", "what is the meal limit when travelling?", "600", "R-55", "team offsite", "yes"],
             expect={"stage": "SUBMITTED", "cited": ["§3.2"], "n_items": 1}),
    Scenario("UC6", "Multi-item claim with foreign currency",
             "Second expense in USD converted with the dated sample rate; summary; totals.",
             ["taxi 450 yesterday", "R-70", "also a meal of 45 USD on 1 Dec", "R-71", "project travel",
              "show me my claim so far", "yes"],
             expect={"stage": "SUBMITTED", "n_items": 2}),
    Scenario("UC7", "Claim status and late receipt",
             "Status lists outstanding documents; attaching an invoice completes the claim.",
             ["lodging 6000 for 1 night yesterday", "no receipt", "client visit", "yes", "what's the status of my claim?",
              "attach receipt INV-77.pdf"],
             expect={"stage": "SUBMITTED", "claim_status": "SUBMITTED"}),
    # ---------------------------------------------------------------- negative / edge scenarios
    Scenario("N1", "Invalid amounts repeated -> hand-off", "Three unusable answers end in a finance-desk hand-off.",
             ["I had lunch yesterday", "-500", "abc", "0"],
             expect={"reply_contains": ["finance desk"], "n_items": 1}),
    Scenario("N2", "Future date refused", "A date after today is explained and not stored.",
             ["taxi 500 on 30 Dec"], expect={"reply_contains": ["in the future"], "n_items": 1}),
    Scenario("N3", "Expired expense rejected by policy (§1.2)", "A 65-day-old item is not reimbursable and cannot be submitted.",
             ["taxi 500 on 1 Oct 2026 receipt R-4 for client visit", "yes"],
             expect={"stage": "CONFIRMING", "reply_contains": ["§1.2", "None of these items is reimbursable"]}),
    Scenario("N4", "Alcohol rejected, then food-only correction", "§3.3 rejection followed by a corrected amount.",
             ["dinner 1400 yesterday with wine receipt R-8 for team offsite", "make it 900, food only", "yes"],
             expect={"stage": "SUBMITTED", "reimbursable": 900}),
    Scenario("N5", "Unsupported currency", "'yen' is refused instead of silently treated as rupees.",
             ["taxi 5000 yen yesterday"], expect={"reply_contains": ["can only convert"], "n_items": 1}),
    Scenario("N6", "Off-topic and empty input", "Out-of-scope text and blank input get graceful replies.",
             ["tell me a joke about cats", "   "], expect={"reply_contains": ["didn't catch anything"]}),
]
