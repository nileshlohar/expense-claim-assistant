# Video recording script (Microsoft Stream, 12-20 min)

Live app used for the demo: https://expense-claim-assistant.streamlit.app/
Repo: https://github.com/nileshlohar/expense-claim-assistant (tag `assignment-1`)

## 1. What the assignment requires (checklist)

| Requirement (assignment PDF, "Individual technical contribution and Microsoft Stream video") | Where this script covers it |
|---|---|
| 12-20 minute screen-and-voice recording, not slides only | Section 2: target 17 min; every segment is a live screen |
| All four members individually identified, equal share of the demo | Intro (each says name + reg. no.), four equal segments |
| Each member identifies their own files / functions / classes / APIs | Each segment: "Code to show" |
| Each member explains one design decision | Each segment: "Design decision" |
| Each member runs their own component or a test | Each segment: "Run" (a `pytest` command + live chat) |
| Each member describes one technical challenge and its resolution | Each segment: "Challenge" |
| Show application startup, repository structure, scenario execution, evidence of working code | Naveen's segment (startup, repo tree); all segments (scenarios) |
| Five use cases demonstrated across the recording | UC1 Naveen, UC2 Nilesh, UC3 JK, UC4 + UC5 Amey |
| Report, commits and video agree | Section 6: timestamps go into `docs/contribution_matrix.md` and the report |
| Upload to Microsoft Stream with working faculty access, test playback | Section 6 |
| No credentials or private data in repo, report or video | Section 5 |

**Do we need to show code? Yes.** The assignment says slides-only is insufficient and each member must identify and explain their own
files/functions. Spend about one third of each segment on code (editor or GitHub), one third on the live app, one third on the test run
plus design decision and challenge.

## 2. Timing

Assignment example: a 16-minute video with 2 minutes shared intro/wrap-up gives each student about 3.5 minutes.

| Time | Who | What |
|---|---|---|
| 0:00-2:00 | All four, Nilesh leads | Intro: names + reg. numbers, problem, objectives, architecture diagram |
| 2:00-5:30 | Naveen (M4) | Startup, repo structure, API/UI, UC1 |
| 5:30-9:00 | Nilesh (M1) | NLU, UC2 (missing info, context carry-over), LLM fallback |
| 9:00-12:30 | JK (M2) | Dialogue manager, UC3 (user correction), error handling |
| 12:30-16:00 | Amey (M3) | Policy engine, RAG, tools, UC4 (missing docs), UC5 (policy Q&A) |
| 16:00-17:00 | All four | Full test run, one limitation each, Phase II in one sentence |

**Minimum per person: 3:00. Target: 3:30. Maximum: 4:00.** With four segments of 3:00 plus 2:00 intro and 1:00 wrap-up the video is 15:00,
comfortably above the 12:00 floor; with four segments of 4:00 it is 19:00, under the 20:00 ceiling. Rehearse with a timer. Each person must
speak on their own part in their own voice; nobody reads another member's segment.

## 3. Setup before recording (everyone)

- One clone of the repo at tag `assignment-1` (the video must match the submitted tag): `git checkout assignment-1`.
- Terminal with the venv active (`source .venv/bin/activate`); font size large enough to read when recorded.
- Browser tabs open in this order: live app, GitHub repo, GitHub PRs page, `docs/architecture.md` on GitHub.
- In the live app, sidebar: choose **E1001 - Asha Verma (G3)**. Click **New conversation** before each use case.
- Open the live app a few minutes early (Streamlit puts idle apps to sleep) and send one test message.
- Dates in the prompts ("yesterday", "3-5 Dec", "1 Dec") assume recording within a few days of 6 Dec 2026 (30-day window). If you record later, change the fixed dates.
- Recording: a Teams meeting with recording on works (the recording lands in Stream); each member shares their own screen for their segment. Any screen recorder is fine as long as the final file is uploaded to Stream.
- Do a full dry run first. Keep the unedited best take.

Sidebar to point at while chatting: **Stage**, **Intent**, **Awaiting** (the pending slot), the items table, **Reimbursable (INR)**, **Cited** clauses,
latency and mode. Each person ties the part of the sidebar to their own layer.

## 4. Segments

Every segment ends with the four mandatory statements: (1) my GitHub contribution, (2) one design decision, (3) I run my test,
(4) one technical challenge and how I resolved it.

### 4.1 Intro, 0:00-2:00 (all four, Nilesh leads)

1. 0:00-0:40: each says one sentence: "I am <name>, registration <no.>, I own <layer>."
   - Nilesh Lohar, 2025AA05156, NLU
   - Jayakrishnan J., 2025AA05072, dialogue management
   - S Naveen Kumar, 2025AA05014, interface, QA and evaluation
   - Amey Mudras, 2025AA05442, backend: policy, retrieval, tools, storage
2. 0:40-1:30 (Nilesh): ClaimBot is a conversational expense-claim assistant for employees. It collects claim details, applies a sample expense policy, and flags missing documentation (Appendix A, project 21). Data is synthetic. Objectives: intent accuracy, slot F1, policy correctness, task success, citation hit rate (`results/metrics.md`).
3. 1:30-2:00 (Nilesh): show `docs/architecture.md` on GitHub, the per-turn flow: preprocess, intent and slots (rules first, LLM only when unsure), dialogue manager, tools (policy engine, retrieval, claims store), reply. "Each of us now shows our own layer."

### 4.2 Naveen (M4): interface, QA, evaluation. 2:00-5:30

**Screen plan**
1. (0:00-0:40) Startup, local terminal: `python -m uvicorn app.api.main:app --port 8000`, then in a second terminal `python -m streamlit run app/ui/streamlit_app.py`. Say: "Streamlit talks to the API, and if the API is not reachable it falls back to an in-process bot, which is how our public deployment works." Then switch to the public link.
2. (0:40-1:10) Repository structure: `tree -L 2 -I '__pycache__|.venv'` or the GitHub file view: `app/` (nlu, dialogue, backend, api, ui), `tests/`, `scripts/`, `docs/`, `README.md`, `.env.example`.
3. (1:10-2:10) Code: `app/api/main.py` `create_app` and the `/chat` validation (empty or too-long messages return a clear error), `app/factory.py` `build_manager` (the one place where NLU, tools, memory and the dialogue manager are wired), `app/ui/streamlit_app.py` `call_backend` (API first, in-process fallback).
4. (2:10-2:50) **UC1 live** in the Streamlit app (New conversation first):
   - `I took a taxi yesterday for Rs 2000, receipt R-1001, for a client visit`
   - the bot shows the policy result and asks to submit; point at the sidebar (Stage, items table, Reimbursable)
   - `yes` -> claim ID returned, status SUBMITTED
5. (2:50-3:20) **Run:** `pytest tests/test_api.py tests/test_scenarios.py -q`. Mention that the scenarios include negative and edge cases. Open `docs/transcripts/UC1.md` or `docs/test_report.md` for 5 seconds.
6. (3:20-3:30) Show your PR (#4) on GitHub as commit evidence.

**Design decision:** one `build_manager` factory and an in-process fallback in the UI, so the same code runs behind the API, in the CLI, in tests and on the public URL. Also `CLAIMBOT_TODAY` pins the clock so "yesterday" scenarios give identical results in tests.

**Challenge (documented in `docs/tech_decisions.md`):** newer FastAPI releases broke `TestClient` with the installed `opentelemetry-api`, so API tests failed. Resolved by pinning `fastapi==0.115.14`, which is why `requirements.txt` has an exact version.

### 4.3 Nilesh (M1): NLU. 5:30-9:00

**Screen plan**
1. (0:00-1:00) Code, `app/nlu/`:
   - `preprocess.py`: `parse_amounts` (handles `Rs 2,000`, `2.4k`, spelled-out numbers), `parse_date` (yesterday, last friday, `3-5 Dec`), `fix_typos`
   - `intent.py`: `classify` returns an intent and a confidence
   - `pipeline.py`: `NLU.parse` and `_llm_fallback`, the guard-rails
2. (1:00-2:10) **UC2 live** (New conversation): missing information, short replies fill the pending slot, context carries over:
   - `I want to claim a hotel stay`
   - `12000`
   - `3-5 Dec`
   - `R-2002`
   - `client workshop in Pune`
   - `yes`
   After each answer point at **Awaiting** in the sidebar changing (amount, dates, receipt, purpose): the bot asks only for what is still missing.
3. (2:10-2:40) LLM fallback (the live app uses the hosted model; local Ollama/Qwen is the documented path). In a new conversation try a phrasing the rules miss:
   - `I coughed up two thousand rupees for a cab last friday`
   - `spent twelve hundred on an ola ride yesterday`
   Say: rules handle most turns; the LLM is only asked on low confidence and cannot override control intents. If the live model does not trigger or misbehaves, show `results/llm_vs_rules.md` instead (rules 8/12 fully correct, rules plus LLM 12/12 on the hard set; say that this set is small and team-written, so the gap matters more than the absolute number).
4. (2:40-3:10) **Run:** `pytest tests/test_nlu.py -q` (64 tests: parsing, intents, LLM guard-rails with a stub model, invalid JSON).
5. (3:10-3:30) Show your PR (#3) on GitHub, and the initial scaffold commit.

**Design decision:** rules first, LLM second. Rules are fast (sub-millisecond), auditable and deterministic; the LLM is a safety net only below `INTENT_CONFIDENCE_THRESHOLD = 0.6`, with temperature 0, a fixed seed, and a timeout that falls back to rules.

**Challenge:** the first evaluation run of the 1.5B model showed it overriding intents, copying the prompt's example slots, and inventing slot values on corrections. Resolved by guard-rails in `_llm_fallback` (the LLM may only relabel low-confidence turns with a content intent, rules win on conflict, invented correction slots are dropped, a policy paraphrase must cite a retrieved clause and add no new numbers) plus two intent-rule fixes, each covered by a test.

### 4.4 JK (M2): dialogue, state, memory, NLG. 9:00-12:30

**Screen plan**
1. (0:00-1:10) Code, `app/dialogue/manager.py`: `DialogueManager.handle` (one turn end to end), `_dispatch` (routes by intent), `_collect` (slot filling, pending slot, retry counting), `_on_correct` (applies a correction to the right item and re-runs the policy), `_on_attach` (receipt attachment). Then `app/dialogue/state.py` (stages and session persistence), `memory.py` (short-term window, employee defaults) and `nlg.py` (`ask`, `review`, `policy_answer`).
2. (1:10-2:10) **UC3 live** (New conversation): user correction re-applies the policy:
   - `taxi yesterday Rs 2000 receipt R-11 for client visit`
   - `actually it was 3,500 not 2,000`
   - the bot updates the same item and the reimbursable amount becomes 3,000 with the taxi cap `[§4.2]`; point at the sidebar totals changing
   - `yes`
3. (2:10-2:50) **Error handling live** (New conversation): retry limit and hand-off:
   - `I had lunch yesterday`
   - `-500`, then `abc`, then `0`
   - after three unusable answers the bot hands off to the finance desk. Optionally, in another chat: `taxi 500 on 30 Dec` (a future date is refused with an explanation).
4. (2:50-3:20) **Run:** `pytest tests/test_dialogue.py -q` (27 tests: slot order, carry-over, corrections, multi-item, retries, hand-off).
5. (3:20-3:30) Show your PR (#2) on GitHub.

**Design decision:** a deterministic frame-based dialogue manager (slots, stages, pending slot) instead of an LLM agent loop, so policy outcomes and retries are exact, testable and reproducible without a model.

**Challenge:** pick the one you really faced and describe it in your own words. Candidates grounded in the code: deciding which item a correction applies to when there are several items ("actually it was 3,500" vs "attach receipt for the dinner", see `_resolve_attach_target`); telling a short answer to the pending question ("12000") apart from new information; stopping retry loops with the three-strikes hand-off. Say what failed, what you changed, and which test now guards it.

### 4.5 Amey (M3): backend, policy, retrieval, tools, storage. 12:30-16:00

**Screen plan**
1. (0:00-1:10) Code, `app/backend/`:
   - `policy_engine.py`: `PolicyEngine.assess_claim` and `_assess_item` (caps by category and grade, receipt thresholds, 30-day window, alcohol exclusion, attendees for client entertainment, approval tiers, duplicates)
   - `data/categories.yaml` and `data/policy.md` (numbered clauses, which give stable `§` citations)
   - `policy_rag.py`: `PolicyIndex.search` (clause chunks, BM25 plus re-rank, optional dense retrieval)
   - `tools.py`: `ToolRegistry.dispatch` and `TOOL_SCHEMAS`; `claims_store.py` (SQLite)
2. (1:10-2:10) **UC4 live** (New conversation): missing documentation flagged, then attached:
   - `client dinner yesterday 8000`
   - `Rahul Sharma and Meena Iyer`
   - `no receipt`
   - `annual client review`
   - `yes`
   - the bot saves the claim as pending documents and lists what is missing with clause citations
   - `attach receipt R-9001 for the dinner` -> "All documents are in", status SUBMITTED
3. (2:10-2:50) **UC5 live** (New conversation): policy question with citation, then the claim resumes:
   - `I had lunch yesterday`
   - `what is the meal limit when travelling?` -> answer quotes the clause with `[Policy §3.2]`; point at **Cited** in the sidebar
   - `600`, `R-55`, `team offsite`, `yes`
4. (2:50-3:20) **Run:** `pytest tests/test_policy_engine.py tests/test_rag.py -q` (30 tests: caps, receipts, FX, duplicates, approval tiers, stable citations, expected clause in the top 3).
5. (3:20-3:30) Show your PR (#1) on GitHub.

**Design decision:** amounts and caps are computed by a deterministic engine from YAML rules; retrieval is used only to explain the policy with a citation. Answers are extractive (clause text plus `[Policy §x.y]`), so the bot cannot invent a limit.

**Challenge:** pick the one you really faced and describe it in your own words. Candidates grounded in the code: grade- and headcount-dependent caps (the lodging cap differs by grade); converting foreign-currency items with the rate on or before the expense date (`fx.py`); getting stable `§` citations by chunking the policy per clause; duplicate detection against stored history. Say what failed, what you changed, and which test guards it.

### 4.6 Wrap-up, 16:00-17:00 (all four)

1. (Naveen, 16:00-16:15) Run the full `pytest` in the terminal: all 156 tests pass.
2. One limitation each (about 10 seconds), from `docs/tech_decisions.md`:
   - Nilesh: NLU is tuned to the phrasings we saw; the labelled set is team-written, so accuracy is optimistic.
   - JK: employee identity is a typed ID, there is no authentication; one claim flow per session.
   - Amey: policy, FX table and employees are synthetic; SQLite with a single lock is not for concurrent load.
   - Naveen: the hosted demo data resets on restart, and the LLM path was measured on a small set only.
3. (Nilesh, 16:40-17:00) Phase II in one sentence (`docs/phase2_proposal.md`), then "Thank you".

## 5. Do and do not

- Do show your own files, run your own test, and speak in your own words. The evaluator can ask for a live viva or code walkthrough on exactly this.
- Do keep the sidebar visible so the viewer sees stage, pending slot and citations change.
- Do not show `.env`, the Streamlit **Secrets** panel, or any API key, anywhere in the video (the hosted LLM key lives there).
- Do not scroll through large files; jump to the named function and talk for 20-30 seconds.
- Do not read a script word for word, and do not present another member's module.
- If the live app misbehaves on a take, say so honestly and retake; do not edit it into something it is not.

## 6. After recording

1. Note the real start and end time of each segment and paste them into `docs/contribution_matrix.md` (the "Own functions explained in video" column) and into the report's contribution table.

   | Member | Reg. no. | Module | Video timestamp | Demonstrated | Repository evidence |
   |---|---|---|---|---|---|
   | Nilesh Lohar | 2025AA05156 | NLU | `mm:ss-mm:ss` | UC2, LLM fallback, `tests/test_nlu.py` | PR #3, `app/nlu/*` |
   | Jayakrishnan J. | 2025AA05072 | Dialogue | `mm:ss-mm:ss` | UC3, errors, `tests/test_dialogue.py` | PR #2, `app/dialogue/*` |
   | S Naveen Kumar | 2025AA05014 | Interface and QA | `mm:ss-mm:ss` | startup, UC1, API tests, scenarios | PR #4, `app/api/*`, `app/ui/*`, `scripts/*` |
   | Amey Mudras | 2025AA05442 | Backend | `mm:ss-mm:ss` | UC4, UC5, policy and RAG tests | PR #1, `app/backend/*` |

2. Upload to Microsoft Stream. Set sharing so faculty (institutional access) can open it, then open the link in a private window or another account and play it to the end.
3. Put the Stream link and the GitHub link in the report. Check that the video is between 12 and 20 minutes.
