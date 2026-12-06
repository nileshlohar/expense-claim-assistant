# Contribution matrix (TEMPLATE - to be completed by the team)

The rubric awards marks on each member's **own** GitHub history and video explanation. Fill this in only with work each member actually
committed and can explain. Commit under your own git identity; do not commit on behalf of someone else.

Proposed ownership by architecture layer (4 members; adjust to your team size):

| Member | Name / reg. no. | Layer | Files | Key functions to be able to explain | Tests |
|---|---|---|---|---|---|
| M1 | _fill in_ | NLU | `app/nlu/{preprocess,extractor,intent,context,pipeline,llm_client,prompts}.py`, `tests/data/nlu_labeled.jsonl`, `tests/data/nlu_hard.jsonl`, `scripts/eval_llm.py` | `parse_amounts`, `parse_date`, `extract_slots`, `classify`, `NLU.parse`, `_llm_fallback` guards, `fix_typos` | `tests/test_nlu.py` |
| M2 | _fill in_ | Dialogue, state, memory, NLG | `app/dialogue/{state,memory,nlg,manager}.py` | `DialogueManager.handle/_dispatch/_collect/_advance/_on_correct/_on_attach/_resolve_attach_target`, `NLG.ask/review/policy_answer` | `tests/test_dialogue.py` |
| M3 | _fill in_ | Backend: policy, tools, data, RAG | `app/schemas.py`, `app/backend/{policy_engine,policy_rag,tools,claims_store,fx}.py`, `app/backend/data/*` | `PolicyEngine.assess_claim/_assess_item`, `PolicyIndex.search`, `ToolRegistry.dispatch`, `ClaimsStore` | `tests/test_policy_engine.py`, `tests/test_rag.py` |
| M4 | _fill in_ | API, UI, QA, evaluation, repo hygiene | `app/{config,factory,cli}.py`, `app/api/*`, `app/ui/*`, `scripts/{eval,scenarios,run_transcripts}.py`, `tests/{conftest,test_api,test_scenarios}.py`, `requirements*.txt`, `pytest.ini`, `Makefile`, `.env.example`, `README.md` | `create_app`, `/chat` validation, `build_manager`, `scripts/eval.py` metrics, scenario design | `tests/test_api.py`, `tests/test_scenarios.py` |

`docs/*` is split by author (each member writes and commits the section about their own layer); record that below. `app/schemas.py` is owned by M3 but `DialogueState` is M2's contract - changes to it go through a PR both review.

## To fill per member

| Member | Commits (hashes / count) | PRs or branches | Own functions explained in video (timestamps) | Individual contribution summary |
|---|---|---|---|---|
| M1 | | | | |
| M2 | | | | |
| M3 | | | | |
| M4 | | | | |

## Suggested commit order (when the team agrees the split)

Build bottom-up so every commit leaves the tests green: (1) M4 scaffold: config, schemas, `.gitignore`, `requirements.txt`; (2) M3 data + policy engine + tests;
(3) M3 claims store, RAG, tools; (4) M1 preprocess/extractor/intent + tests; (5) M1 LLM client, pipeline; (6) M2 state, memory, nlg;
(7) M2 manager + tests; (8) M4 factory, API, CLI, UI, API tests; (9) M4 scenarios, transcripts, eval; (10) docs split by author. Tag `assignment-1` when final.
