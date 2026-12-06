# Test report

Run: `pytest` (Python 3.11.17, `CLAIMBOT_TODAY=2026-12-05`, `LLM_BACKEND=none`) -> **156 passed**.
Re-generate the scenario evidence with `python scripts/run_transcripts.py` and the metrics with `python scripts/eval.py`.

| File | Module | Tests | Covers |
|---|---|---|---|
| `tests/test_llm_client.py` | M1 | 8 | hosted Groq client with HTTP mocked: no key, request shape, 429/404/bad payload, network error, thinking-block stripping, backend selection |
| `tests/test_nlu.py` | M1 | 64 | amount/date/count parsing, slot extraction, intent rules, LLM fallback with a stub model, invalid-JSON handling, LLM guard-rails (no control-intent override, no flip of an expense into a correction, invented slots dropped) |
| `tests/test_dialogue.py` | M2 | 27 | slot order, context carry-over, corrections, multi-item, retries and hand-off, persistence, long-term memory, category handling (train/bus, ambiguous "travel", unknown category), attaching documents to the right item in multi-item drafts |
| `tests/test_policy_engine.py` | M3 | 18 | caps, receipt thresholds, grade-dependent lodging cap, expiry, alcohol, FX, duplicates, approval tiers |
| `tests/test_rag.py` | M3 | 12 | stable citations, stemming, expected clause in top-3, off-topic query returns nothing |
| `tests/test_api.py` | M4 | 8 | health, multi-turn session over HTTP, citations, validation errors |
| `tests/test_scenarios.py` | M4 | 19 | use cases UC1-UC7 and negative/edge cases |

## Functional tests: expected vs actual (selected, end to end)

| # | Test | Input | Expected | Actual |
|---|---|---|---|---|
| 1 | `test_uc1_simple_claim_submitted` | taxi, Rs 2000, receipt, purpose in one message; "yes" | status OK, reimbursable 2,000, claim `C-000001` SUBMITTED | as expected (pass) |
| 2 | `test_uc2_missing_information_collected_over_turns` | "claim a hotel stay" then short answers | asks amount, date, nights, receipt, purpose in order; submits | as expected (pass) |
| 3 | `test_uc3_correction_reapplies_policy` | "actually it was 3,500 not 2,000" | amount updated, capped at 3,000, cites §4.2 | as expected (pass) |
| 4 | `test_uc4_missing_docs_flagged_then_attached` | client dinner, no receipt; later "attach receipt R-9001" | PENDING_DOCS with §6.3 finding; then SUBMITTED | as expected (pass) |
| 5 | `test_uc5_question_then_resume_claim` | policy question mid-claim | answer with `[Policy §3.2]`; pending slot re-asked | as expected (pass) |
| 6 | `test_uc6_multi_item_foreign_currency_total` | taxi + "45 USD" meal | two items, USD converted at dated rate, summed | as expected (pass) |
| 7 | `test_second_expense_is_a_new_item_and_total_accumulates` | two expenses | total 1,050 | as expected (pass) |
| 8 | `test_multi_turn_session_over_http` | `/chat` x2, `/claims`, `/session` | stage CONFIRMING then SUBMITTED, claim retrievable | as expected (pass) |

## Negative and edge tests (>= 2 required)

| # | Test | Input | Expected | Actual |
|---|---|---|---|---|
| N1 | `test_neg_nonpositive_amount_rejected_with_explanation` | amount "-500" | explained, amount not stored, slot re-asked | as expected (pass) |
| N2 | `test_neg_future_date_rejected` | "taxi 500 on 30 Dec" | "in the future", date not stored | as expected (pass) |
| N3 | `test_neg_expired_expense_rejected_by_policy` | expense 65 days old; then "yes" | REJECTED (§1.2), cannot be submitted | as expected (pass) |
| N4 | `test_neg_unsupported_currency_is_not_treated_as_rupees` | "5000 yen" | refused, lists supported currencies | as expected (pass) |
| N5 | `test_neg_alcohol_rejected_then_food_only_correction_accepted` | dinner with wine; "make it 900, food only" | REJECTED (§3.3), then OK | as expected (pass) |
| N6 | `test_neg_empty_and_offtopic_messages` | blank; "tell me a joke" | graceful replies, no crash | as expected (pass) |
| N7 | `test_neg_attach_without_valid_reference_is_refused` | "attach receipt xyz" | refused at NLU and tool layer; claim stays PENDING_DOCS | as expected (pass) |
| N8 | repeated invalid amounts (`scripts/scenarios.py` N1) | "-500", "abc", "0" | after 3 retries, hand-off to finance desk | as expected (pass) |

## Evaluation metrics

See [`results/metrics.md`](../results/metrics.md): intent accuracy, slot F1, 27 policy cases, retrieval hit@k, 13 scripted scenarios, latency.
Metric definitions: *intent accuracy* = exact match on 66 labelled utterances (also reported with `start_claim` and `provide_info` merged because
the manager treats them identically); *slot F1* = micro F1 over slot key/value pairs for slot-consuming intents; *hit@k* = gold clause in the top k;
*task success* = scripted conversation reaches the expected final stage, item count, amount and cited clause.

## Limitations of the evidence

The NLU set is small and team-authored, so those figures are optimistic. The unit tests drive the LLM fallback with a stub; a real `qwen2.5:1.5b-instruct` run is reported separately in `results/llm_vs_rules.md` (12 hard paraphrases: rules only 8/12 fully correct, rules + LLM 12/12; the set doubles as a development set because bugs it exposed were fixed afterwards). Frequent failure modes
we know of: free-text purposes that look like categories, unusual date phrasings, and amounts written in words beyond simple cases.
