# Contribution matrix

Team: Nilesh Lohar (2025AA05156), Jayakrishnan J. (2025AA05072), S Naveen Kumar (2025AA05014), Amey Mudras (2025AA05442).

Demo video: [Microsoft Stream](https://wilpbitspilaniacin0-my.sharepoint.com/:v:/g/personal/2025aa05156_wilp_bits-pilani_ac_in/IQCsCk8Q0fVzRpb9d60uLtenAR9EujiRu4EIYj3xaZqSjpw?e=jddgQK&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJTdHJlYW1XZWJBcHAiLCJyZWZlcnJhbFZpZXciOiJTaGFyZURpYWxvZy1MaW5rIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXcifX0%3D) (19:37). Timestamps below refer to this video.

Ownership by architecture layer. Each member committed their own layer under their own GitHub identity and explains it in the video.

| Member | Name / reg. no. | Layer | Files | Key functions to be able to explain | Tests |
|---|---|---|---|---|---|
| M1 | Nilesh Lohar (2025AA05156) | NLU | `app/nlu/{preprocess,extractor,intent,context,pipeline,llm_client,prompts}.py`, `tests/data/nlu_labeled.jsonl`, `tests/data/nlu_hard.jsonl`, `scripts/eval_llm.py` | `parse_amounts`, `parse_date`, `extract_slots`, `classify`, `NLU.parse`, `_llm_fallback` guards, `fix_typos` | `tests/test_nlu.py` |
| M2 | Jayakrishnan J. (2025AA05072) | Dialogue, state, memory, NLG | `app/dialogue/{state,memory,nlg,manager}.py` | `DialogueManager.handle/_dispatch/_collect/_advance/_on_correct/_on_attach/_resolve_attach_target`, `NLG.ask/review/policy_answer` | `tests/test_dialogue.py` |
| M3 | Amey Mudras (2025AA05442) | Backend: policy, tools, data, RAG | `app/schemas.py`, `app/backend/{policy_engine,policy_rag,tools,claims_store,fx}.py`, `app/backend/data/*` | `PolicyEngine.assess_claim/_assess_item`, `PolicyIndex.search`, `ToolRegistry.dispatch`, `ClaimsStore` | `tests/test_policy_engine.py`, `tests/test_rag.py` |
| M4 | S Naveen Kumar (2025AA05014) | API, UI, QA, evaluation, repo hygiene | `app/{factory,cli}.py`, `app/api/*`, `app/ui/*`, `scripts/{eval,scenarios,run_transcripts}.py`, `tests/{conftest,test_api,test_scenarios}.py`, `Makefile`, `README.md` | `create_app`, `/chat` validation, `build_manager`, `scripts/eval.py` metrics, scenario design | `tests/test_api.py`, `tests/test_scenarios.py` |

Repo scaffold (`app/config.py`, `requirements*.txt`, `pytest.ini`, `.env.example`, `.gitignore`) was committed by Nilesh Lohar as the initial commit. `docs/*` and `scripts/eval_llm.py` were committed by Nilesh Lohar in the final PR. `app/schemas.py` is owned by M3 but `DialogueState` is M2's contract - changes to it go through a PR both review.

## Contribution record

Each layer was merged into `main` through one pull request. The PRs were squash-merged, so each appears on `main` as one commit; the individual commits are visible on the PR pages.

| Member | Commit on `main` | Pull request | Own functions explained in video (timestamps) | Individual contribution summary |
|---|---|---|---|---|
| M1 Nilesh Lohar | `bae1593` (scaffold), `4114ba7`, plus the final docs/eval PR | #3, #5 | 0:00-2:10 (overview), 5:06-9:24 (NLU), 19:06-19:37 (closing) | NLU layer, LLM fallback and its guards, NLU labelled sets, LLM-vs-rules evaluation, repo scaffold, documentation |
| M2 Jayakrishnan J. | `f391c7d` | #2 | 9:24-13:11 | Dialogue manager, state, memory, NLG, dialogue tests |
| M3 Amey Mudras | `290e3dc` | #1 | 13:11-19:06 | Schemas, policy engine, policy RAG, tools, claims store, backend data and tests |
| M4 S Naveen Kumar | `279c3ac` | #4 | 2:10-5:06 | API, UI, CLI, factory, scenarios, transcripts, evaluation, API/scenario tests, README |
