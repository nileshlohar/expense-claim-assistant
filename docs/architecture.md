# Architecture

Every box below is a real module in `app/`. Diagrams are Mermaid (render in GitHub, VS Code, or export to PNG for the PDF report).

## 1. High-level view

```mermaid
flowchart LR
    U[Employee] --> UI[Streamlit UI<br/>ui/streamlit_app.py]
    U --> CLI[CLI<br/>cli.py]
    UI -->|HTTP| API[FastAPI<br/>api/main.py<br/>validation.py, logging_utils.py]
    CLI --> DM
    UI -.->|API down: in-process| DM
    API --> DM[DialogueManager<br/>dialogue/manager.py]
    DM --> NLU[NLU pipeline<br/>nlu/pipeline.py]
    DM --> TOOLS[ToolRegistry<br/>backend/tools.py]
    DM --> NLG[NLG<br/>dialogue/nlg.py]
    DM --> MEM[(Memory<br/>dialogue/memory.py, state.py)]
    NLU -.->|fallback only| LLM[[LLM client<br/>Ollama / HF Qwen2.5 / Null]]
    NLG -.->|optional paraphrase| LLM
    TOOLS --> POL[PolicyEngine<br/>policy_engine.py + categories.yaml]
    TOOLS --> RAG[PolicyIndex<br/>policy_rag.py + policy.md]
    TOOLS --> FX[FxTable<br/>fx.py + fx_rates.json]
    TOOLS --> DB[(SQLite<br/>claims_store.py)]
    MEM --> DB
```

## 2. Per-turn data flow (the code path of `DialogueManager.handle`)

```mermaid
sequenceDiagram
    participant C as Client (UI/CLI/API)
    participant V as api/validation.py
    participant D as DialogueManager.handle
    participant N as NLU.parse
    participant T as ToolRegistry
    participant G as NLG
    participant S as SessionStore (SQLite)
    C->>V: message, session_id, employee_id
    V->>D: validated text (empty / >1000 chars handled)
    D->>S: load DialogueState (or create)
    D->>N: text + NLUContext(pending_slot, stage, has_items, today)
    N-->>D: NLUResult(intent, confidence, slots, source)
    D->>D: _dispatch -> handler (_collect, _on_correct, _on_policy, ...)
    D->>T: lookup_employee / check_policy / search_policy / submit_claim / attach_receipt
    T-->>D: ClaimAssessment, policy hits, claim id
    D->>G: ask(slot) / review / findings / policy_answer
    G-->>D: reply text (+ [Policy §x.y] citations)
    D->>S: save state (write-through)
    D-->>C: TurnResult(reply, intent, slots, stage, tool_trace, latency_ms)
```

## 3. NLU pipeline (module M1)

```mermaid
flowchart TD
    T[text] --> P[preprocess.normalize<br/>parse_amounts, parse_date, parse_count]
    P --> E[extractor.extract_slots<br/>category, amount, currency, date, nights,<br/>attendees, receipt_ref, purpose, item target]
    E --> I[intent.classify<br/>priority rules + context<br/>-> intent, confidence]
    I --> Q{confident, or<br/>LLM unavailable?}
    Q -->|yes| R[NLUResult source=rules]
    Q -->|no: conf < 0.6, no slots found in a longer message,<br/>or spelled-out number missed| L[LLM JSON extraction<br/>prompts.py]
    L --> VAL[_validate_llm_slots<br/>schema + range checks]
    VAL -->|valid| M[merge: rules win on conflict<br/>source=rules+llm]
    VAL -->|invalid / timeout| R
```

## 4. Dialogue state machine (module M2)

```mermaid
stateDiagram-v2
    [*] --> GREETING
    GREETING --> COLLECTING: expense mentioned
    COLLECTING --> COLLECTING: missing slot -> ask (pending_slot)\ncorrection / add item / remove item
    COLLECTING --> CONFIRMING: all required slots filled -> policy review shown
    CONFIRMING --> COLLECTING: change / add another expense
    CONFIRMING --> SUBMITTED: yes + READY (or PENDING_DOCS -> saved as PENDING_DOCS)
    CONFIRMING --> CONFIRMING: yes but NOT_REIMBURSABLE (refused)
    SUBMITTED --> SUBMITTED: status / attach receipt
    SUBMITTED --> COLLECTING: new expense starts a fresh claim
    COLLECTING --> GREETING: cancel / reset
```
Policy questions (`ask_policy`) never change the stage: the answer is given and the pending question is re-asked.

## 5. Policy and retrieval (module M3)

```mermaid
flowchart LR
    C[ClaimDraft] --> A[PolicyEngine.assess_claim]
    CY[categories.yaml<br/>caps, receipt thresholds, tiers] --> A
    F[FxTable.to_inr<br/>dated rate on/before expense date] --> A
    H[(past claims<br/>duplicate check §1.4)] --> A
    A --> R[ClaimAssessment<br/>item status OK/CAPPED/NEEDS_DOCS/REJECTED<br/>issues + § citations, missing docs, approval tier]
    Q[policy question] --> B[BM25 over clause chunks]
    B --> RR[heuristic re-rank<br/>+ optional MiniLM dense via RRF]
    RR --> X[extractive answer<br/>text + Policy §x.y]
    X -.->|optional| LL[LLM paraphrase<br/>accepted only if grounded]
```

## State contract (`app/schemas.py`)

`DialogueState{session_id, employee_id, stage, claim: ClaimDraft, active_item_idx, pending_slot, retry_counts, turns[], last_assessment, last_claim_id}`;
`ClaimDraft{claim_id, employee_id, purpose, status, items[LineItem]}`;
`LineItem{category, amount, currency, date, merchant, nights, attendees, pre_approval_id, receipt_ref, flags}`.
Context carry-over is implemented by two fields: `pending_slot` (what the bot just asked, so "12000" is read as the amount) and
`active_item_idx` (which item "it" refers to).

## Course mapping

| Module | Where |
|---|---|
| L1 agent action loop | pipeline above; `DialogueManager.handle` |
| L2 prompting, structured output | `nlu/prompts.py`, JSON-schema extraction, validation in `nlu/pipeline.py` |
| L3 conversation state / orchestration | `dialogue/manager.py`, `state.py`, `docs/tech_decisions.md` (model and latency trade-offs) |
| L4 tools and function calling | `backend/tools.py` (`TOOL_SCHEMAS`, `dispatch`) |
| L5 memory | `dialogue/memory.py` (short-term window, long-term employee memory), SQLite sessions |
| L6-L8 retrieval, RAG, citations | `backend/policy_rag.py`, grounded answers in `dialogue/nlg.py` |
