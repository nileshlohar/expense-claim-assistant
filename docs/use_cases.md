# Problem statement and use cases

**ClaimBot** helps an employee file a reimbursement: it collects the claim details through conversation, applies a sample expense policy
(caps, receipt thresholds, 30-day window, approval tiers) and flags missing documentation, citing the policy clause for every finding.

- **Domain:** corporate finance / HR operations. **Primary user:** an employee; **secondary:** the finance reviewer who reads the claim summary.
- **Boundary:** synthetic employees, policy, FX rates and claims only. "Submit" writes a row in a mock SQLite store; no payment, no real PII.
- **Measurable objectives:** see `results/metrics.md` for the targets and measured values.

## Use cases (each is executed by `tests/test_scenarios.py` and produces `docs/transcripts/<ID>.md`)

| ID | Use case | Context carry-over | Missing-info prompts | User correction | Evidence |
|---|---|---|---|---|---|
| UC1 | Simple compliant claim: taxi, everything in one message, then submit | one message fills five slots; "yes" refers to the shown draft | none needed | - | [UC1](transcripts/UC1.md) |
| UC2 | Missing information: "claim a hotel stay" | each short reply ("12000", "3-5 Dec", "R-2002") fills `pending_slot`; date range gives nights | amount, date, nights, receipt, purpose in policy order | - | [UC2](transcripts/UC2.md) |
| UC3 | User correction re-applies policy | "it/that" resolves to the active item; "3,500 not 2,000" finds the item by old amount | - | amount changed, taxi capped at INR 3,000 [§4.2] | [UC3](transcripts/UC3.md) |
| UC4 | Missing documentation flagged | attendees/receipt/purpose asked in turn; later "attach receipt R-9001 for the dinner" finds the claim | attendees (§6.2), receipt (§6.3), purpose (§1.5) | - | [UC4](transcripts/UC4.md) |
| UC5 | Policy question with citation, then resume | the pending question is re-asked after the answer | amount, receipt, purpose | - | [UC5](transcripts/UC5.md) |
| UC6 | Multi-item claim with foreign currency | second expense becomes item 2; totals accumulate | per-item receipts | - | [UC6](transcripts/UC6.md) |
| UC7 | Claim status and late receipt | claim id remembered in the session | receipt | - | [UC7](transcripts/UC7.md) |

UC1-UC5 are the five required use cases; UC6-UC7 are extras. Negative/edge scenarios N1-N6 (repeated invalid amounts with hand-off,
future date, expired expense, alcohol, unsupported currency, off-topic/empty input) are in `scripts/scenarios.py` and `tests/test_scenarios.py`.

## Sample policy (excerpt of `app/backend/data/policy.md`)

Receipts above INR 500 (§2.1); lodging/air/entertainment always need documents (§2.2, §2.3, §6.3); taxi cap INR 3,000 (§4.2); train/bus/metro cap INR 5,000 (§4.4); meals INR 1,500/day
(§3.2); lodging INR 6,000/night (G4-G5: 9,000) (§5.1); entertainment INR 2,500 per person incl. the employee (§6.1); alcohol never reimbursable
(§3.3); 30-day submission window (§1.2); training needs a pre-approval ID (§9.1); approval tiers 5,000 / 25,000 (§10).
