"""Pluggable local-LLM clients (module M1; course L2/L3).

All backends share one tiny interface and *never raise*: on timeout, missing server or missing library
they return ``None`` so the rule-based path takes over. This keeps the app runnable (and the tests
deterministic) without a GPU, a model download or an API key.

    LLM_BACKEND=none    -> NullClient (default)
    LLM_BACKEND=ollama  -> OllamaClient  (OLLAMA_URL, OLLAMA_MODEL=qwen2.5:1.5b-instruct)
    LLM_BACKEND=hf      -> HFTransformersClient (HF_MODEL_ID=Qwen/Qwen2.5-1.5B-Instruct)
    LLM_BACKEND=groq    -> GroqClient (GROQ_API_KEY, GROQ_MODEL) - hosted, for the public demo only
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Optional, Protocol

import requests

from app import config

log = logging.getLogger("claimbot.llm")


class LLMClient(Protocol):
    name: str
    available: bool
    last_latency_ms: float

    def generate(self, system: str, user: str, max_tokens: int = 256) -> Optional[str]: ...


class NullClient:
    name = "none"
    available = False
    last_latency_ms = 0.0

    def generate(self, system: str, user: str, max_tokens: int = 256) -> Optional[str]:
        return None


class OllamaClient:
    """Calls a local Ollama server (https://ollama.com). Greedy decoding (temperature 0) with a fixed seed."""

    available = True

    def __init__(self, url: Optional[str] = None, model: Optional[str] = None, timeout: Optional[float] = None,
                 seed: Optional[int] = None):
        self.url = (url or config.env("OLLAMA_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or config.env("OLLAMA_MODEL", "qwen2.5:1.5b-instruct")
        self.timeout = float(timeout or config.env("LLM_TIMEOUT_S", "20"))
        self.seed = int(seed if seed is not None else config.env("LLM_SEED", "42"))
        self.name = f"ollama:{self.model}"
        self.last_latency_ms = 0.0

    def generate(self, system: str, user: str, max_tokens: int = 256) -> Optional[str]:
        t0 = time.perf_counter()
        try:
            r = requests.post(
                f"{self.url}/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "options": {"temperature": 0, "seed": self.seed, "num_predict": max_tokens},
                },
                timeout=self.timeout,
            )
            r.raise_for_status()
            return r.json()["message"]["content"]
        except Exception as exc:  # network, timeout, bad payload ... -> fall back to rules
            log.warning("ollama call failed (%s); falling back to rules", exc)
            return None
        finally:
            self.last_latency_ms = (time.perf_counter() - t0) * 1000


class GroqClient:
    """Hosted OpenAI-compatible endpoint (Groq), used for the public Streamlit demo where Ollama cannot run.

    Needs ``GROQ_API_KEY``; without it ``available`` is False and the rule-based path is used. Same guard-rails as
    every backend: temperature 0, never raises, any error (timeout, 429 rate limit, bad payload) returns ``None``.
    Note that user text leaves the machine - the demo only ever sees synthetic data.
    """

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None, timeout: Optional[float] = None,
                 base_url: Optional[str] = None):
        self.api_key = api_key or config.env("GROQ_API_KEY")
        self.model = model or config.env("GROQ_MODEL", "qwen/qwen3.8-27b")
        self.base_url = (base_url or config.env("GROQ_BASE_URL", "https://api.groq.com/openai/v1")).rstrip("/")
        self.timeout = float(timeout or config.env("LLM_TIMEOUT_S", "20"))
        self.name = f"groq:{self.model}"
        self.available = bool(self.api_key)
        self.last_latency_ms = 0.0

    def generate(self, system: str, user: str, max_tokens: int = 256) -> Optional[str]:
        if not self.available:
            return None
        t0 = time.perf_counter()
        try:
            r = requests.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "temperature": 0,
                    "max_tokens": max_tokens,
                },
                timeout=self.timeout,
            )
            if r.status_code >= 400:
                log.warning("groq call failed: HTTP %s %s; falling back to rules", r.status_code, r.text[:200])
                return None
            text = r.json()["choices"][0]["message"]["content"] or ""
            # thinking models may prepend their reasoning; keep only the answer
            return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip() or None
        except Exception as exc:  # network, timeout, bad payload ... -> fall back to rules
            log.warning("groq call failed (%s); falling back to rules", type(exc).__name__)
            return None
        finally:
            self.last_latency_ms = (time.perf_counter() - t0) * 1000


class HFTransformersClient:  # pragma: no cover - requires optional heavy dependencies / model download
    """In-process Hugging Face model, as in the course hands-on (Qwen2.5-Instruct chat template, greedy decoding)."""

    def __init__(self, model_id: Optional[str] = None):
        self.model_id = model_id or config.env("HF_MODEL_ID", "Qwen/Qwen2.5-1.5B-Instruct")
        self.name = f"hf:{self.model_id}"
        self.available = False
        self.last_latency_ms = 0.0
        self._tok = self._model = None
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
            self._torch = torch
            self._tok = AutoTokenizer.from_pretrained(self.model_id)
            self._model = AutoModelForCausalLM.from_pretrained(self.model_id, torch_dtype="auto", device_map="auto")
            self.available = True
        except Exception as exc:
            log.warning("HF model unavailable (%s); falling back to rules", exc)

    def generate(self, system: str, user: str, max_tokens: int = 256) -> Optional[str]:
        if not self.available:
            return None
        t0 = time.perf_counter()
        try:
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            prompt = self._tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            inputs = self._tok(prompt, return_tensors="pt").to(self._model.device)
            with self._torch.no_grad():
                out = self._model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False)
            return self._tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        except Exception as exc:
            log.warning("HF generation failed (%s)", exc)
            return None
        finally:
            self.last_latency_ms = (time.perf_counter() - t0) * 1000


def get_llm_client(backend: Optional[str] = None) -> LLMClient:
    backend = (backend or config.llm_backend()).lower()
    if backend == "ollama":
        return OllamaClient()
    if backend == "hf":
        return HFTransformersClient()
    if backend == "groq":
        return GroqClient()
    return NullClient()


def parse_json_object(raw: Optional[str]) -> Optional[dict[str, Any]]:
    """Extract the first JSON object from an LLM reply (handles code fences / chatter)."""
    if not raw:
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None
