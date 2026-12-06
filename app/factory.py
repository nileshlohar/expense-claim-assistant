"""Dependency wiring: one place that assembles NLU, tools, memory, state store and the dialogue manager."""
from __future__ import annotations

from typing import Optional

from app import config
from app.backend.claims_store import Database
from app.backend.tools import ToolRegistry
from app.dialogue.manager import DialogueManager
from app.dialogue.memory import LongTermMemory
from app.dialogue.nlg import NLG
from app.dialogue.state import SessionStore
from app.nlu.llm_client import LLMClient, get_llm_client
from app.nlu.pipeline import NLU


def build_manager(db_path: Optional[str] = None, llm: Optional[LLMClient] = None) -> DialogueManager:
    """``db_path=':memory:'`` gives an isolated in-memory instance (tests, evaluation runs)."""
    db = Database(db_path or config.db_path())
    llm = llm if llm is not None else get_llm_client()
    tools = ToolRegistry(db=db)
    return DialogueManager(tools=tools, nlu=NLU(llm), store=SessionStore(db), ltm=LongTermMemory(db), nlg=NLG(tools.engine, llm))
