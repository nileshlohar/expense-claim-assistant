# Video recording script (Microsoft Stream, 12-20 min, recorded as four clips and merged)

Live app used for the demo: https://expense-claim-assistant.streamlit.app/
Repo: https://github.com/nileshlohar/expense-claim-assistant (tag `assignment-1`)

## 1. What the assignment requires (checklist)

| Requirement (assignment PDF, "Individual technical contribution and Microsoft Stream video") | Where this script covers it |
|---|---|
| 12-20 minute screen-and-voice recording, not slides only | Section 2: target 16-17 min in the merged file; every clip is a live screen |
| All four members individually identified, equal share of the demo | Each clip opens with name + reg. no. (and an on-screen caption); four equal clips |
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

## 2. How we record: four clips, one merged video

Each member records their own clip on their own machine; Nilesh joins the clips, in the order below, into **one** video and uploads it to
Stream. The assignment asks for one 12-20 minute recording in which every member is identified, presents and runs their own work. It does
not say the four have to be on one call, but it also does not mention merging, so keep the evidence honest:

- every clip is a real, continuous screen-and-voice recording of that member running their own code (no pre-recorded outputs, no voice-over by someone else);
- only trim dead air at the start and end of a clip; do not cut inside a demo;
- each clip shows the member's own GitHub PR and their own terminal on their own machine;
- the report says in one line that the video was recorded in four parts and joined, with no content edits;
- if you want certainty, ask the course faculty or TA once before recording whether a joined recording is accepted.

### Order and timing of the merged video

| Order | Clip file | Who | Length |
|---|---|---|---|
| 1 | `01_overview_nilesh.mp4` | Nilesh: shared intro (problem, objectives, architecture) | about 1:15 |
| 2 | `02_interface_naveen.mp4` | Naveen (M4): startup, repo structure, UC1, full test run | 3:15-4:15 |
| 3 | `03_nlu_nilesh.mp4` | Nilesh (M1): NLU, UC2, LLM fallback | 3:15-4:15 |
| 4 | `04_dialogue_jk.mp4` | JK (M2): dialogue, UC3, error handling | 3:15-4:15 |
| 5 | `05_backend_amey.mp4` | Amey (M3): policy, RAG, UC4, UC5 | 3:15-4:15 |
| 6 | `06_closing_nilesh.mp4` | Nilesh: Phase II in one sentence, thanks | about 0:30 |

**Each member's own clip: minimum 3:15, target 3:45, maximum 4:15** (this includes a 10-second opening and a 15-second closing; at least
3:00 must be their own code, live demo, test run, design decision and challenge). The assignment's example is about 3.5 minutes per student.
Totals: 14:45 if everyone hits the minimum, about 16:45 at the target, 18:45 at the maximum, inside the 12-20 minute window with margin.
Check the length of the merged file before uploading. Nilesh's overview and closing are shared-intro time, not a bigger share of the
technical demonstration; the four technical clips are equal.

## 3. Setup before recording (every member, on their own machine)

- Clone the repo and check out the submitted tag: `git checkout assignment-1` (the video must match the tag).
- Terminal with the venv active (`source .venv/bin/activate`); large font.
- Browser tabs: live app, your own PR on GitHub, the repo file view.
- In the live app sidebar choose **E1001 - Asha Verma (G3)**; click **New conversation** before each use case. Open the app a few minutes early (idle apps sleep).
- **Same technical settings for all clips** so the merge looks consistent: screen resolution 1920x1080 (or the same scaled size), 30 fps, mp4 (H.264 + AAC), a quiet room, an external or headset mic if possible, no notifications, same browser zoom (about 125%).
- Record with any screen recorder (QuickTime on Mac, Win+G or Clipchamp on Windows, Teams recording of a one-person meeting). Capture system-visible window titles; do not record other tabs, chats or email.
- The prompts' dates ("yesterday", "3-5 Dec", "1 Dec") work within the 30-day window; if you record later than a few days after 6 Dec 2026, adjust the fixed dates.
- Name the file exactly as in the table and send it to Nilesh through OneDrive/Teams (do not commit videos to the repository).
- Do a dry run, then record. Each clip is one continuous take: if you slip, say so and restart the clip.

Sidebar to point at while chatting: **Stage**, **Intent**, **Awaiting** (the pending slot), the items table, **Reimbursable (INR)**, **Cited**
clauses, latency and mode. Tie the part of the sidebar to your own layer.

## 4. Segments

Every clip has the same frame:

- **Opening (first 10 seconds, camera or caption optional):** "I am <name>, registration <no.>, and I own <layer>." Add an on-screen caption with the same text for the first 5 seconds (editor title card or a text slide), so each member is identified even if the audio is poor.
- **Body:** the four mandatory statements: (1) my GitHub contribution (my PR and files), (2) one design decision, (3) I run my test, (4) one technical challenge and how I resolved it.
- **Closing (last 15 seconds):** one current limitation of your layer, in your own words.

Clips are self-contained: do not refer to "the previous speaker" or "the next speaker".

### 4.1 Clip 1: shared overview (Nilesh), about 1:15

1. (0:00-0:10) Opening line: "I am Nilesh Lohar, registration 2025AA05156. This video was recorded in four parts, one per team member; each part is a live run of that member's own layer. The team: Jayakrishnan J., 2025AA05072, dialogue; S Naveen Kumar, 2025AA05014, interface and QA; Amey Mudras, 2025AA05442, backend; and I own the NLU."
2. (0:10-0:50) ClaimBot is a conversational expense-claim assistant for employees. It collects claim details, applies a sample expense policy, and flags missing documentation (Appendix A, project 21). Data is synthetic. Objectives: intent accuracy, slot F1, policy correctness, task success, citation hit rate (`results/metrics.md`).
3. (0:50-1:15) Show `docs/architecture.md` on GitHub, the per-turn flow: preprocess, intent and slots (rules first, LLM only when unsure), dialogue manager, tools (policy engine, retrieval, claims store), reply. "The next four parts show each layer, in this order: interface, NLU, dialogue, backend."

### 4.2 Clip 2: Naveen (M4), interface, QA, evaluation, 3:15-4:15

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
7. (3:30-3:45) Run the full suite once: `pytest` (156 tests pass).

**Closing (limitation):** the hosted demo's data resets on restart, and the LLM path was measured on a small set only.

**Design decision:** one `build_manager` factory and an in-process fallback in the UI, so the same code runs behind the API, in the CLI, in tests and on the public URL. Also `CLAIMBOT_TODAY` pins the clock so "yesterday" scenarios give identical results in tests.

**Challenge (documented in `docs/tech_decisions.md`):** newer FastAPI releases broke `TestClient` with the installed `opentelemetry-api`, so API tests failed. Resolved by pinning `fastapi==0.115.14`, which is why `requirements.txt` has an exact version.

### 4.3 Clip 3: Nilesh (M1), NLU, 3:15-4:15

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

**Closing (limitation):** NLU is tuned to the phrasings we saw; the labelled set is team-written, so the reported accuracy is optimistic.

**Design decision:** rules first, LLM second. Rules are fast (sub-millisecond), auditable and deterministic; the LLM is a safety net only below `INTENT_CONFIDENCE_THRESHOLD = 0.6`, with temperature 0, a fixed seed, and a timeout that falls back to rules.

**Challenge:** the first evaluation run of the 1.5B model showed it overriding intents, copying the prompt's example slots, and inventing slot values on corrections. Resolved by guard-rails in `_llm_fallback` (the LLM may only relabel low-confidence turns with a content intent, rules win on conflict, invented correction slots are dropped, a policy paraphrase must cite a retrieved clause and add no new numbers) plus two intent-rule fixes, each covered by a test.

### 4.4 Clip 4: JK (M2), dialogue, state, memory, NLG, about 3:30 (presented by Nilesh on JK's behalf)

Nilesh speaks this clip. He says clearly at the start that he is presenting on Jayakrishnan's behalf, and speaks about JK in the third person ("he", "his"). Everything shown is JK's own work, from his PR and his files.

**Tabs needed (3):** GitHub PR #2 "Files changed", the live Streamlit app (E1001, New conversation), and the Prayogshala terminal (only for the test run). The PR tab and the app alone are not enough: the assignment requires running a test, and the test run is the part that needs the terminal.

**Script (read it in your own words; the file and function names are what matter)**

1. **Opening (0:00-0:20).** "I am Nilesh Lohar, registration 2025AA05156. In this part I am presenting on behalf of my teammate Jayakrishnan J., registration 2025AA05072. He owns the dialogue layer of ClaimBot: the part that decides what the bot says next. Everything I show now is his work."
2. **His contribution (0:20-1:00).** Show PR #2, "Files changed". Scroll to `app/dialogue/manager.py`, `state.py`, `memory.py`, `nlg.py`, and `tests/test_dialogue.py`.
   "This is Jayakrishnan's pull request, number 2. It adds the dialogue manager, the conversation state, the memory, the reply templates and the dialogue tests. The manager takes what the NLU understood, updates the claim, and picks the next step: ask for a missing detail, show the policy result, or submit."
3. **His design decision (1:00-1:30).** Stay on `manager.py`, at `_dispatch` and `_collect`.
   "His main design decision was a fixed, rule-based dialogue flow instead of letting an LLM drive the conversation. The state tracks the stage, which item is active and which detail the bot is waiting for. That makes every reply predictable and testable, and it works without a model."
4. **Live demo, correction (1:30-2:30).** Switch to the app. Type one line at a time:
   - `taxi yesterday Rs 2000 receipt R-11 for client visit`
   - `actually it was 3,500 not 2,000`
   - `yes`

   "This is the use case his layer handles: a user correction. I give a taxi claim in one message, then correct the amount. The bot changes the same item, does not create a new one, and runs the policy again. The reimbursable amount is now the taxi cap, with the clause cited. The sidebar shows the totals changing."
5. **Running his test (2:30-2:55).** Switch to the terminal: `pytest tests/test_dialogue.py -q`.
   "These are his 27 dialogue tests: asking for missing details in order, carrying context, corrections, several items, and the three-strikes hand-off. All of them pass."
6. **His challenge (2:55-3:35).** Back on GitHub, open `_resolve_attach_target` in `manager.py`, then the test `test_attach_goes_to_the_complete_item_not_the_half_filled_active_one` in `tests/test_dialogue.py`.
   "A problem he found by testing by hand: attaching a receipt when the claim has two items. He entered a train ticket without a receipt, then said 'another train ticket', so the bot was asking for the second amount. Then he said 'attach train.pdf to my earlier claim'. The first version attached the file to the item the bot was currently asking about. That was the unfinished one, so the first ticket stayed without a receipt."
   "He fixed it so an item number the user says always wins, otherwise the file goes to the first finished item that has no receipt, and only then to the current item. There is a test for this, and for attaching the same file twice."
7. **Closing (3:35-3:50).** "One limitation of his layer: the employee is identified by a typed ID with no login, and each session handles one claim at a time."

**Optional, only if time allows (not required):** error handling in the app. `I had lunch yesterday`, then `-500`, `abc`, `0`: after three unusable answers the bot hands off to the finance desk.

### 4.5 Clip 5: Amey (M3), backend, policy, retrieval, tools, storage, 3:15-4:15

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

**Closing (limitation):** the policy, FX table and employees are synthetic, and SQLite with a single lock is not meant for concurrent load.

**Design decision:** amounts and caps are computed by a deterministic engine from YAML rules; retrieval is used only to explain the policy with a citation. Answers are extractive (clause text plus `[Policy §x.y]`), so the bot cannot invent a limit.

**Challenge:** pick the one you really faced and describe it in your own words. Candidates grounded in the code: grade- and headcount-dependent caps (the lodging cap differs by grade); converting foreign-currency items with the rate on or before the expense date (`fx.py`); getting stable `§` citations by chunking the policy per clause; duplicate detection against stored history. Say what failed, what you changed, and which test guards it.

### 4.6 Clip 6: closing (Nilesh), about 0:30

1. (0:00-0:20) Show `docs/phase2_proposal.md` and say the Phase II extension in one sentence.
2. (0:20-0:30) "That was ClaimBot. The code is in the GitHub repository at tag `assignment-1`, and the live demo is at the Streamlit link in the report. Thank you."

## 5. Do and do not

- Do show your own files, run your own test, and speak in your own words. The evaluator can ask for a live viva or code walkthrough on exactly this.
- Do keep the sidebar visible so the viewer sees stage, pending slot and citations change.
- Do not show `.env`, the Streamlit **Secrets** panel, or any API key, anywhere in the video (the hosted LLM key lives there).
- Do not scroll through large files; jump to the named function and talk for 20-30 seconds.
- Do not read a script word for word, and do not present another member's module.
- Do not depend on another member's clip: each clip has its own opening, body and closing.
- Do not use a different resolution, zoom or audio setup from the others; the merge should look like one video.
- If the live app misbehaves on a take, say so honestly and retake; do not edit it into something it is not.

## 6. After recording (Nilesh merges and uploads)

1. Collect the six files and check each is the right length and has clear audio. Keep the originals.
2. Join them in the order of the table in section 2. Options: iMovie or QuickTime (Mac), Clipchamp (Windows), or ffmpeg if all clips share the same settings:

   ```bash
   # list.txt, one line per clip in order:  file '01_overview_nilesh.mp4'  ...  file '06_closing_nilesh.mp4'
   ffmpeg -f concat -safe 0 -i list.txt -c:v libx264 -crf 20 -c:a aac -b:a 128k claimbot_demo.mp4
   ```

   Add the 5-second name caption at the start of clips 2-5 if the members have not already added it.
3. Get each clip's start in the merged file by adding up the durations (`ffprobe -v error -show_entries format=duration -of csv=p=0 <file>` per clip). Check against the merged video by scrubbing to each start.
4. Paste the real times into `docs/contribution_matrix.md` (the "Own functions explained in video" column) and into the report's contribution table:

   | Member | Reg. no. | Module | Video timestamp | Demonstrated | Repository evidence |
   |---|---|---|---|---|---|
   | S Naveen Kumar | 2025AA05014 | Interface and QA | `mm:ss-mm:ss` (clip 2) | startup, UC1, API tests, scenarios | PR #4, `app/api/*`, `app/ui/*`, `scripts/*` |
   | Nilesh Lohar | 2025AA05156 | NLU | `mm:ss-mm:ss` (clip 3) | UC2, LLM fallback, `tests/test_nlu.py` | PR #3, `app/nlu/*` |
   | Jayakrishnan J. | 2025AA05072 | Dialogue | `mm:ss-mm:ss` (clip 4) | UC3, errors, `tests/test_dialogue.py` | PR #2, `app/dialogue/*` |
   | Amey Mudras | 2025AA05442 | Backend | `mm:ss-mm:ss` (clip 5) | UC4, UC5, policy and RAG tests | PR #1, `app/backend/*` |

5. Check the merged file is between 12 and 20 minutes, then upload it to Microsoft Stream. Set sharing so faculty (institutional access) can open it, then open the link in a private window or another account and play it through.
6. Put the Stream link and the GitHub link in the report, with the one line that the video was recorded in four parts and joined without content edits.
