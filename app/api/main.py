"""FastAPI service (module M4).

    uvicorn app.api.main:app --port 8000        # interactive docs at /docs

POST /chat                    one conversational turn (creates a session when session_id is omitted)
GET  /session/{id}            current dialogue state of a session
POST /session/{id}/reset      clear the draft claim of a session
GET  /claims/{claim_id}       a stored (mock) claim with its policy assessment
GET  /policy/search?q=...     retrieval debug endpoint (clause + score)
GET  /health                  liveness + configuration
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request

from app import config
from app.api.logging_utils import log_turn
from app.api.validation import message_problem, sanitize_message, valid_employee_id
from app.dialogue.manager import DialogueManager
from app.factory import build_manager
from app.schemas import ChatRequest, ChatResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")


def create_app(manager: Optional[DialogueManager] = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.manager = manager or build_manager()
        yield

    app = FastAPI(title="ClaimBot - Expense Claim Assistant API", version="1.0.0", lifespan=lifespan)
    if manager is not None:                       # TestClient without lifespan context
        app.state.manager = manager

    def mgr() -> DialogueManager:
        if not hasattr(app.state, "manager"):
            app.state.manager = build_manager()
        return app.state.manager

    @app.middleware("http")
    async def add_timing(request: Request, call_next):
        t0 = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Process-Time-ms"] = f"{(time.perf_counter() - t0) * 1000:.1f}"
        return response

    @app.get("/health")
    def health():
        m = mgr()
        return {"status": "ok", "llm_backend": m.nlu.llm.name, "llm_available": m.nlu.llm.available,
                "today": config.today().isoformat()}

    @app.post("/chat", response_model=ChatResponse)
    def chat(req: ChatRequest):
        text = sanitize_message(req.message)
        problem = message_problem(text)
        if problem:
            raise HTTPException(status_code=422, detail=problem)
        if req.employee_id and not valid_employee_id(req.employee_id):
            raise HTTPException(status_code=422, detail="employee_id must look like E1001")
        m = mgr()
        res = m.handle(req.session_id, text, employee_id=req.employee_id)
        log_turn(res, len(text))
        st = res.state
        return ChatResponse(
            session_id=res.session_id, reply=res.reply, stage=st.stage.value, intent=res.nlu.intent,
            pending_slot=st.pending_slot, claim=st.claim.model_dump(mode="json"),
            assessment=st.last_assessment.model_dump(mode="json") if st.last_assessment else None,
            citations=res.citations, latency_ms=res.latency_ms)

    @app.get("/session/{session_id}")
    def get_session(session_id: str):
        st = mgr().store.load(session_id)
        if st is None:
            raise HTTPException(status_code=404, detail="session not found")
        return {"session_id": st.session_id, "employee_id": st.employee_id, "stage": st.stage.value,
                "pending_slot": st.pending_slot, "claim": st.claim.model_dump(mode="json"),
                "turns": [t.model_dump() for t in st.turns]}

    @app.post("/session/{session_id}/reset")
    def reset_session(session_id: str):
        m = mgr()
        st = m.store.load(session_id)
        if st is None:
            raise HTTPException(status_code=404, detail="session not found")
        m._new_claim(st)
        m.store.save(st)
        return {"session_id": session_id, "stage": st.stage.value}

    @app.get("/claims/{claim_id}")
    def get_claim(claim_id: str):
        rec = mgr().tools.store.get_claim(claim_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="claim not found")
        return {"claim_id": rec["claim_id"], "employee_id": rec["employee_id"], "status": rec["status"],
                "claim": rec["claim"].model_dump(mode="json"),
                "assessment": rec["assessment"].model_dump(mode="json") if rec["assessment"] else None}

    @app.get("/policy/search")
    def policy_search(q: str, k: int = 3):
        return {"query": q, "hits": mgr().tools.search_policy(q, k=min(max(k, 1), 10))}

    return app


app = create_app()
