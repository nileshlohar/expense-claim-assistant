# Phase II proposal (L9-L16, not built in Phase I)

Phase I deliberately stops at L1-L8 (architecture and state, prompting, tools, memory, retrieval/RAG). The assignment lists L9-L16 as "as applicable";
the items below are what we propose to add, each building on an existing Phase I seam.

| Course area | Proposed Phase II work | Phase I seam it extends |
|---|---|---|
| Planning and task decomposition, HITL checkpoints | split a multi-item claim into sub-tasks (validate, price, check docs); explicit human-approval checkpoint before submit for high-value claims | `DialogueManager._advance/_review`; `approval_tiers` in `categories.yaml` |
| Multi-agent roles | extractor, policy-checker and reviewer agents coordinated by the manager | `NLU.parse`, `PolicyEngine`, `NLG` are already separate components |
| LLM tools via MCP | expose `TOOL_SCHEMAS` through an MCP server so any agent can file and query claims | `backend/tools.py` `dispatch` and JSON schemas |
| Evaluation at scale | larger independent labelled set (crowd-written utterances, held out from rule tuning), LLM-as-judge for answer faithfulness, regression gates in CI | `scripts/eval.py`, `tests/data/nlu_labeled.jsonl` |
| Safety and guardrails | prompt-injection tests on free-text fields (purpose, merchant), PII redaction in logs, jailbreak refusals | metadata-only logging in `api/logging_utils.py`; validated LLM outputs |
| AgentOps and observability | traces per turn (intent, tools, latency), dashboards, cost and latency budgets for the local LLM | `TurnResult.tool_trace`, `latency_ms` |
| Governance and audit | immutable audit trail of policy decisions with clause versions; policy versioning; role-based access to claims | `ClaimsStore`, `policy.md` section ids |
| Quality of the LLM path | measure Qwen2.5 1.5B vs 3B on the fallback cases; compare dense + BM25 retrieval | `LLM_BACKEND`, `RAG_DENSE` |

Open risks: no real-model measurements yet; synthetic policy and FX data; identity is a typed ID without authentication.
