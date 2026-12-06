# Technology decisions

| Decision | Choice | Alternatives considered | Why |
|---|---|---|---|
| Dialogue control | Deterministic frame-based slot filling (`dialogue/manager.py`) | LLM-driven agent loop | policy results must be exact and reproducible; slots, retries and stages are testable without a model |
| NLU | Rules first (regex + priority intent rules with confidence), LLM JSON extraction only when confidence is below `INTENT_CONFIDENCE_THRESHOLD=0.6`, or a longer message yields no amount/category/date, or a spelled-out number ("two thousand") was not parsed | LLM for everything; trained classifier | sub-millisecond, no GPU, auditable; the LLM is a safety net for phrasings the rules miss |
| LLM | Local **Qwen2.5-1.5B-Instruct** via Ollama (`qwen2.5:1.5b-instruct`) or HF `Qwen/Qwen2.5-1.5B-Instruct`; default `LLM_BACKEND=none` | hosted APIs; Qwen 3B | no data leaves the machine, free, runs on lab hardware; 3B can be swapped via env if latency allows |
| LLM settings | temperature 0, `LLM_SEED=42`, `LLM_TIMEOUT_S=20`, max 160 tokens for policy answers | sampling | repeatability; timeouts fall back to rules |
| LLM safety | output parsed and validated; rules win on conflict; the LLM may only relabel a low-confidence turn with a *content* intent (never yes/no/submit/cancel); it cannot turn an expense statement into a correction; slots it invents on corrections are dropped; paraphrase accepted only if it cites a retrieved clause and adds no new numbers | trust model output | a 1.5B model invented a category by copying a prompt example, called a plain expense a "correction" and a joke a "greeting"; each of these is now guarded and tested |
| Policy | YAML rules (`categories.yaml`) mirroring `policy.md`, evaluated in `policy_engine.py` | policy-by-prompt / RAG-only | amounts and caps must be computed, not retrieved; RAG is used only to *explain* the policy |
| Retrieval | clause-level chunks, BM25 (`rank-bm25`) + heuristic re-rank; optional MiniLM dense + RRF (`RAG_DENSE=1`) | dense only; fixed-size chunks | the policy has 30 short numbered clauses, so clause chunks give stable `§` citations; BM25 is enough at this size |
| Answers | extractive: clause text + `[Policy §x.y]` | free generation | cannot hallucinate a limit |
| Persistence | SQLite (`claims_store.py`): sessions, mock claims, employee memory | JSON files; Postgres | zero setup, single file, transactional |
| API / UI | FastAPI + Streamlit + CLI | Gradio; Flask | typed contracts (pydantic), TestClient tests, quick UI |
| Reproducibility | `CLAIMBOT_TODAY` pins "today"; synthetic FX table by week | live clock / FX API | relative dates ("yesterday") and the 30-day window would otherwise change test results |

## Versions used for the reported results

Python 3.11.17; fastapi 0.115.14 (pinned: newer releases broke `TestClient` with the installed opentelemetry-api), starlette 0.46.2,
pydantic 2.14.4, uvicorn 0.55.0, rank-bm25 0.2.2, PyYAML 6.0.4, streamlit 1.68.0, pytest 9.2.0, pytest-env 1.9.0, httpx 0.29.0, requests 2.34.2.
Results in `results/metrics.md` were produced with `LLM_BACKEND=none`.

## Latency / cost trade-off

Rules path: p50 about 0.1 ms per turn (see `results/metrics.md`), zero cost. LLM path (Ollama, `qwen2.5:1.5b-instruct`, laptop, greedy decoding):
about 0.4-0.7 s per call for slot extraction (max 160 tokens) and about 0.5 s for a policy paraphrase, measured in `results/llm_vs_rules.md`
and `docs/transcripts_ollama/`. Only low-confidence turns pay this cost (1 of the 49 scripted-scenario turns), which is why the LLM is a fallback and not the main path.

## Known limitations

- NLU is tuned to English and the phrasings seen during development; the labelled set was written by the team, so reported accuracy is optimistic.
- The LLM path was measured only for Ollama with the 1.5B model on a 12-utterance development set; the `hf` backend is untested and 3B was not compared.
- Employee identity is a typed ID (no authentication); the FX table and policy are synthetic.
- Single SQLite connection guarded by a lock: fine for coursework scale, not for concurrent production load.
