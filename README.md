# ClaimBot - Expense Claim Assistant

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://expense-claim-assistant.streamlit.app/)

**Demo video (Microsoft Stream, 19:37):** [watch the Phase I walkthrough](https://wilpbitspilaniacin0-my.sharepoint.com/:v:/g/personal/2025aa05156_wilp_bits-pilani_ac_in/IQCsCk8Q0fVzRpb9d60uLtenAR9EujiRu4EIYj3xaZqSjpw?e=jddgQK&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJTdHJlYW1XZWJBcHAiLCJyZWZlcnJhbFZpZXciOiJTaGFyZURpYWxvZy1MaW5rIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXcifX0%3D)

Task-oriented conversational AI for **Assignment 1, Phase I** (Conversational AI, S1-26_AIMLCZG521, BITS Pilani WILP).
Project: Appendix A #21 *Expense claim assistant* - **collect claim details, apply a sample expense policy, flag missing documentation.**

ClaimBot talks an employee through an expense claim: it extracts what you say (amounts, dates, categories, receipts, attendees),
asks for whatever is missing, applies a sample policy (caps, receipt rules, 30-day window, approval tiers), explains its findings
with `[Policy §x.y]` citations, accepts corrections, and submits to a **mock** claims store. All data (employees, policy, FX rates,
claims) is synthetic; nothing is ever paid.

## Quick start

Requires Python 3.11+. No GPU, network or API key is needed for the default mode.

```bash
python3.11 -m venv .venv && source .venv/bin/activate     # every new terminal: `source .venv/bin/activate` again
pip install -r requirements.txt     # or: pip install -r requirements.lock  (exact versions used for the reported results)
cp .env.example .env            # optional; defaults work as-is

pytest                          # 156 tests, deterministic (date pinned by pytest.ini)

# 1) API + Streamlit UI (two terminals)
python -m uvicorn app.api.main:app --port 8000
python -m streamlit run app/ui/streamlit_app.py     # opens http://localhost:8501

# 2) or the terminal chat
python -m app.cli --employee E1001

# 3) reproduce the report artefacts
python scripts/run_transcripts.py              # -> docs/transcripts/*.md
python scripts/eval.py                         # -> results/metrics.{json,md}
```

Try (employee `E1001`, Asha Verma, grade G3):

```
I took a taxi yesterday for Rs 2000, receipt R-1001, for a client visit   -> policy check, asks to submit
actually it was 3,500 not 2,000                                          -> correction, capped at INR 3,000 [§4.2]
what is the meal limit when travelling?                                  -> cited policy answer [§3.2]
```

Other synthetic employees: `E1002`-`E1006` (grades G1-G5; the lodging cap differs by grade).
If the UI cannot reach the API it falls back to an in-process bot, so `streamlit run` alone also works.

> **Troubleshooting:** `ModuleNotFoundError: No module named 'rank_bm25'` (or fastapi, pydantic ...) means the command ran with the
> system Python instead of the project's virtual environment. Activate it first (`source .venv/bin/activate`, the prompt shows `(.venv)`),
> and start the servers with `python -m uvicorn ...` / `python -m streamlit ...` so the active interpreter is used. Python 3.11+ is required.

## Optional: local LLM (Qwen2.5)

The default `LLM_BACKEND=none` is fully rule-based. A local LLM only adds (a) a JSON-schema slot-extraction fallback when the rules are
unsure and (b) an optional paraphrase of policy answers, accepted only if it cites a retrieved clause and adds no new numbers.
Its output is validated; the rules win on conflict, and any failure falls back to the rules.

```bash
# Ollama
ollama pull qwen2.5:1.5b-instruct
LLM_BACKEND=ollama uvicorn app.api.main:app --port 8000
# or HuggingFace transformers
pip install -r requirements-llm.txt
LLM_BACKEND=hf HF_MODEL_ID=Qwen/Qwen2.5-1.5B-Instruct uvicorn app.api.main:app --port 8000
```

The Ollama path has been run against a real `qwen2.5:1.5b-instruct` (about 0.4-0.7 s per LLM call on a laptop; the `hf` backend is untested).
Compare the two modes with:

```bash
LLM_BACKEND=ollama python scripts/eval_llm.py         # -> results/llm_vs_rules.md (rules-only vs rules+LLM on hard paraphrases)
LLM_BACKEND=ollama python scripts/eval.py             # -> results/metrics_ollama.md
LLM_BACKEND=ollama python scripts/run_transcripts.py  # -> docs/transcripts_ollama/
```

## Public demo (Streamlit Community Cloud)

**Live app: https://expense-claim-assistant.streamlit.app/** (synthetic data only; the app sleeps when idle, so the first load can take a minute).

The Streamlit app runs the whole bot in-process when no API is reachable, so it deploys on its own.

1. share.streamlit.io -> *New app* -> repo `nileshlohar/expense-claim-assistant`, branch `main`, main file `app/ui/streamlit_app.py`, Python 3.11.
2. *Advanced settings -> Secrets* (never commit these):
   ```toml
   LLM_BACKEND = "none"          # rules only (deterministic, recommended for recorded demos)
   CLAIMBOT_DB = "/tmp/claimbot.db"
   # optional hosted LLM fallback instead of the local Qwen model:
   # LLM_BACKEND = "groq"
   # GROQ_API_KEY = "..."
   # GROQ_MODEL = "qwen/qwen3.8-27b"   # Preview model on Groq; check it is still listed in the console
   ```
3. Data is synthetic and the SQLite file is wiped on restart (claim IDs reset). With `groq`, user text is sent to Groq;
   if the key is missing, rate-limited or the call fails, the bot silently uses the rules.

## Configuration (`.env.example`)

| Variable | Default | Meaning |
|---|---|---|
| `LLM_BACKEND` | `none` | `none` / `ollama` / `hf` |
| `OLLAMA_URL`, `OLLAMA_MODEL` | `http://localhost:11434`, `qwen2.5:1.5b-instruct` | Ollama backend |
| `HF_MODEL_ID` | `Qwen/Qwen2.5-1.5B-Instruct` | transformers backend |
| `LLM_TIMEOUT_S`, `LLM_SEED` | `20`, `42` | timeout and seed (temperature is always 0) |
| `CLAIMBOT_DB` | `claimbot.db` | SQLite file: sessions, mock claims, long-term memory |
| `CLAIMBOT_TODAY` | *(real date)* | pin "today" (YYYY-MM-DD) for reproducible runs |
| `API_URL` | `http://localhost:8000` | where the Streamlit UI finds the API |
| `RAG_DENSE` | off | set `1` for MiniLM dense retrieval fused with BM25 (needs `sentence-transformers`) |

## API

| Endpoint | Purpose |
|---|---|
| `POST /chat` `{message, session_id?, employee_id?}` | one conversation turn; returns reply, intent, slots, stage, tool trace, latency |
| `GET /session/{id}` / `POST /session/{id}/reset` | inspect / clear a session |
| `GET /claims/{id}` | look up a submitted mock claim |
| `GET /policy/search?q=...` | retrieve policy clauses with citations |
| `GET /health` | liveness and active LLM backend |

## Project layout

```
app/
  config.py  schemas.py  factory.py          settings, pydantic models, dependency wiring
  nlu/        preprocess  extractor  intent  llm_client  prompts  pipeline       (M1)
  dialogue/   state  memory  nlg  manager                                       (M2)
  backend/    policy_engine  policy_rag  tools  claims_store  fx  data/*          (M3)
  api/ ui/    main  validation  logging_utils  streamlit_app  + cli.py           (M4)
tests/        test_nlu  test_dialogue  test_policy_engine  test_rag  test_api  test_scenarios  (+ data/nlu_labeled.jsonl)
scripts/      scenarios.py  run_transcripts.py  eval.py  eval_llm.py
docs/         architecture  use_cases  tech_decisions  test_report  contribution_matrix  report_outline  phase2_proposal  transcripts/
results/      metrics.json  metrics.md
```

## Documentation

- [Architecture diagrams](docs/architecture.md) | [Use cases](docs/use_cases.md) | [Technology decisions](docs/tech_decisions.md)
- [Test report](docs/test_report.md) | [Evaluation results](results/metrics.md) | [LLM vs rules](results/llm_vs_rules.md) | [Transcripts](docs/transcripts/index.md)
- [Contribution matrix](docs/contribution_matrix.md)
- [Demo video on Microsoft Stream](https://wilpbitspilaniacin0-my.sharepoint.com/:v:/g/personal/2025aa05156_wilp_bits-pilani_ac_in/IQCsCk8Q0fVzRpb9d60uLtenAR9EujiRu4EIYj3xaZqSjpw?e=jddgQK&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJTdHJlYW1XZWJBcHAiLCJyZWZlcnJhbFZpZXciOiJTaGFyZURpYWxvZy1MaW5rIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXcifX0%3D) (19:37, four members)
- UI screenshot: [docs/ui_screenshot.png](docs/ui_screenshot.png) | Prayogshala run (pytest 156 passed + CLI claim flow): [docs/prayogshala_screenshot.png](docs/prayogshala_screenshot.png)
- [Report outline](docs/report_outline.md) | [Phase II proposal](docs/phase2_proposal.md)

## Scope

Phase I implements course modules L1-L8 (architecture and state, prompting/structured output, tools, memory, retrieval/RAG with
citations). Planning, multi-agent roles, LLM-judge evaluation, prompt-injection guardrails, AgentOps and governance (L9-L16) are
proposed for Phase II - see [docs/phase2_proposal.md](docs/phase2_proposal.md).
