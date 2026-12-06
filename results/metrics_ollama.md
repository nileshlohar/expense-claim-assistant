# Phase-I evaluation results

Pinned date 2026-12-05 | LLM backend: `ollama` | 1 repeated runs | identical across runs: **True**

> Strict accuracy counts `start_claim` vs `provide_info` as different intents, but the dialogue manager handles both identically (add/fill an expense), so the merged figure is the one that affects behaviour.

> Caveat: the labelled NLU set was written by the team and the rules were tuned on similar phrasings, so NLU figures are an optimistic upper bound meant for regression tracking, not an independent benchmark.

| Metric | Target | Result |
|---|---|---|
| Intent accuracy, strict (66 utterances) | - (see note) | 80.3% |
| Intent accuracy, start_claim = provide_info | >= 90% | 100.0% |
| Slot F1 (slot-consuming intents) | >= 85% | 100.0% (P 100.0%, R 100.0%) |
| Policy-decision correctness (27 cases) | 100% | 27/27 |
| Retrieval hit@1 / hit@3 / MRR@3 (23 queries) | hit@3 >= 90% | 95.7% / 100.0% / 0.98 |
| Off-topic queries correctly returning no clause | all | 3/3 |
| Scripted scenario task success (13 scenarios, 7 use cases + 6 negative) | >= 90% | 13/13 |
| Avg turns to complete a use case | - | 5.1 |
| Turn latency p50 / p95 / max (ms) | < 100 ms | 0.17 / 1.12 / 758.16 |
| NLU parse latency p50 / p95 (ms) | - | 0.12 / 1.55 |

## Slot F1 by key

| Slot | F1 |
|---|---|
| amount | 1.00 |
| attendees | 1.00 |
| category | 1.00 |
| claim_id | 1.00 |
| currency | 1.00 |
| date | 1.00 |
| employee_id | 1.00 |
| merchant | 1.00 |
| nights | 1.00 |
| pre_approval_id | 1.00 |
| purpose | 1.00 |
| receipt_ref | 1.00 |
| target | 1.00 |

## Policy cases (expected vs actual)

| Case | Expected | Actual | Pass |
|---|---|---|---|
| taxi within cap | OK / 2000 | OK / 2000 | yes |
| taxi over cap | CAPPED / 3000 | CAPPED / 3000 | yes |
| taxi 500 needs no receipt | OK / 500 | OK / 500 | yes |
| taxi 501 needs receipt | NEEDS_DOCS | NEEDS_DOCS / 501 | yes |
| meal 900 needs receipt | NEEDS_DOCS | NEEDS_DOCS / 900 | yes |
| meal over daily cap | CAPPED / 1500 | CAPPED / 1500 | yes |
| train over cap | CAPPED / 5000 | CAPPED / 5000 | yes |
| train 501 needs ticket | NEEDS_DOCS | NEEDS_DOCS / 501 | yes |
| air over cap | CAPPED / 15000 | CAPPED / 15000 | yes |
| air always needs ticket | NEEDS_DOCS | NEEDS_DOCS / 5000 | yes |
| lodging G3 capped | CAPPED / 12000 | CAPPED / 12000 | yes |
| lodging G4 higher cap | OK / 15000 | OK / 15000 | yes |
| lodging needs invoice | NEEDS_DOCS | NEEDS_DOCS / 1000 | yes |
| entertainment capped per head | CAPPED / 7500 | CAPPED / 7500 | yes |
| entertainment needs attendees | NEEDS_DOCS | NEEDS_DOCS / 2500 | yes |
| supplies capped | CAPPED / 5000 | CAPPED / 5000 | yes |
| internet capped | CAPPED / 1000 | CAPPED / 1000 | yes |
| training needs pre-approval | NEEDS_DOCS | NEEDS_DOCS / 8000 | yes |
| training with pre-approval | OK / 8000 | OK / 8000 | yes |
| alcohol rejected | REJECTED / 0 | REJECTED / 0 | yes |
| 30 days old still valid | OK / 500 | OK / 500 | yes |
| 31 days old expired | REJECTED / 0 | REJECTED / 0 | yes |
| future date rejected | REJECTED / 0 | REJECTED / 0 | yes |
| negative amount rejected | REJECTED / 0 | REJECTED / 0 | yes |
| claim total 2,000 -> §10.1 | 10.1 | 10.1 | yes |
| claim total 12,000 -> §10.2 | 10.2 | 10.2 | yes |
| claim total 30,000 -> §10.3 | 10.3 | 10.3 | yes |

## Scenarios

| ID | Scenario | Turns | Pass | Failures |
|---|---|---|---|---|
| UC1 | Simple compliant claim | 2 | yes |  |
| UC2 | Missing information collected over several turns | 6 | yes |  |
| UC3 | User correction re-applies the policy | 3 | yes |  |
| UC4 | Missing documentation flagged, then attached | 6 | yes |  |
| UC5 | Policy question with citation, then resume the claim | 6 | yes |  |
| UC6 | Multi-item claim with foreign currency | 7 | yes |  |
| UC7 | Claim status and late receipt | 6 | yes |  |
| N1 | Invalid amounts repeated -> hand-off | 4 | yes |  |
| N2 | Future date refused | 1 | yes |  |
| N3 | Expired expense rejected by policy (§1.2) | 2 | yes |  |
| N4 | Alcohol rejected, then food-only correction | 3 | yes |  |
| N5 | Unsupported currency | 1 | yes |  |
| N6 | Off-topic and empty input | 2 | yes |  |
