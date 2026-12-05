from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Optional

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import DATA_DIR

_CLAUSE = re.compile(r"^- \*\*§(\d+\.\d+)\s+([^*]+?)\*\*\s*(.+)$")
_HEADING = re.compile(r"^## (\d+)\.\s+(.+)$")

_STOP = {
    "the", "a", "an", "is", "are", "of", "to", "for", "in", "on", "and", "or", "be", "it", "can", "i", "my", "me",
    "what", "how", "do", "does", "this", "that", "with", "when", "if", "at", "as", "by", "from", "any", "there",
    "should", "will", "would", "am", "was", "were", "have", "has", "not", "than", "up", "per", "its",
}

_RAW_CATEGORY_HINTS = {
    "meal": "meals", "meals": "meals", "lunch": "meals", "dinner": "meals", "breakfast": "meals",
    "food": "meals", "alcohol": "meals",
    "taxi": "travel", "cab": "travel", "flight": "travel", "air": "travel", "uber": "travel", "ola": "travel",
    "hotel": "lodging", "stay": "lodging", "night": "lodging", "lodging": "lodging",
    "client": "client", "entertainment": "client",
    "receipt": "documentation", "invoice": "documentation", "document": "documentation", "bill": "documentation",
    "approval": "approvals", "approve": "approvals", "approver": "approvals",
    "training": "training", "course": "training", "certification": "training",
    "internet": "internet", "phone": "internet", "wifi": "internet",
    "deadline": "general", "days": "general", "late": "general", "old": "general", "window": "general",
}


def stem(word: str) -> str:
    """Small suffix stripper: meals->meal, travelling->travel, limits->limit, reimbursable stays."""
    w = word.lower()
    if len(w) > 5 and w.endswith("ing"):
        w = w[:-3]
        if len(w) > 2 and w[-1] == w[-2]:
            w = w[:-1]
    elif len(w) > 4 and w.endswith("ed"):
        w = w[:-2]
    elif len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    return w


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in re.findall(r"[a-zA-Z0-9]+", text.lower()) if t not in _STOP]


# Stem hint keys once so they align with stemmed query tokens
_CATEGORY_HINTS: dict[str, str] = {stem(k): v for k, v in _RAW_CATEGORY_HINTS.items()}


@dataclass
class Chunk:
    section: str       # "3.2"
    title: str         # "Daily meal limit."
    text: str
    heading: str       # "Meals"

    @property
    def cid(self) -> str:
        return f"§{self.section}"

    @property
    def full_text(self) -> str:
        return f"{self.title} {self.text}"


@dataclass
class Hit:
    cid: str
    section: str
    title: str
    text: str
    score: float


def load_chunks(path=None) -> list[Chunk]:
    chunks: list[Chunk] = []
    heading = ""
    for line in (path or DATA_DIR / "policy.md").read_text().splitlines():
        h = _HEADING.match(line)
        if h:
            heading = h.group(2).strip()
            continue
        m = _CLAUSE.match(line)
        if m:
            chunks.append(
                Chunk(
                    section=m.group(1),
                    title=m.group(2).strip().rstrip("."),
                    text=m.group(3).strip(),
                    heading=heading,
                )
            )
    return chunks


class PolicyIndex:
    def __init__(self, path=None, dense: Optional[bool] = None):
        self.chunks = load_chunks(path)
        self._by_section: dict[str, Chunk] = {c.section: c for c in self.chunks}

        # Precompute token sets and lowercased labels once
        self._title_token_sets: list[set[str]] = [set(tokenize(c.title)) for c in self.chunks]
        self._heading_title_lower: list[str] = [f"{c.heading} {c.title}".lower() for c in self.chunks]

        self._bm25 = BM25Okapi([tokenize(f"{c.full_text} {c.heading}") for c in self.chunks])
        self._dense = None
        use_dense = dense if dense is not None else os.environ.get("RAG_DENSE") == "1"
        if use_dense:
            self._dense = self._try_load_dense()

    # ---- optional dense retriever -------------------------------------------------
    def _try_load_dense(self):
        try:  # pragma: no cover - needs optional heavy dependency
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            emb = model.encode([c.full_text for c in self.chunks], normalize_embeddings=True)
            return model, emb
        except Exception:
            return None

    def _dense_rank(self, query: str) -> list[int]:  # pragma: no cover
        model, emb = self._dense
        q = model.encode([query], normalize_embeddings=True)[0]
        sims = emb @ q
        return np.argsort(-sims).tolist()

    # ---- search ---------------------------------------------------------------------
    def search(self, query: str, k: int = 3, min_score: float = 0.5) -> list[Hit]:
        q_tokens = tokenize(query)
        if not q_tokens or not self.chunks:
            return []

        scores = self._bm25.get_scores(q_tokens)
        n = len(self.chunks)

        if self._dense is not None:
            lexical_rank = sorted(range(n), key=lambda i: -scores[i])
            fused = [0.0] * n
            for rank_list in (lexical_rank, self._dense_rank(query)):
                for r, i in enumerate(rank_list):
                    fused[i] += 1.0 / (60 + r)
            top_fused = max(fused) or 1.0
            base = [f / top_fused for f in fused]  # normalized to 0..1
        else:
            top_lex = float(max(scores)) if n else 1.0
            scale = top_lex if top_lex > 0 else 1.0
            base = [float(scores[i]) / scale for i in range(n)]

        # Heuristic re-ranker: title overlap + category-heading boost
        q_set = set(q_tokens)
        hint_headings = {_CATEGORY_HINTS[t] for t in q_set if t in _CATEGORY_HINTS}

        ranked_indices: list[tuple[int, float]] = []
        for i, c in enumerate(self.chunks):
            s = base[i]
            if s <= 0:
                continue
            if self._dense is None and scores[i] <= 0:
                continue

            title_tokens = self._title_token_sets[i]
            if title_tokens:
                s += 0.25 * len(q_set & title_tokens) / len(title_tokens)

            if hint_headings and any(h in self._heading_title_lower[i] for h in hint_headings):
                s += 0.3

            ranked_indices.append((i, s))

        ranked_indices.sort(key=lambda kv: -kv[1])

        out: list[Hit] = []
        for i, s in ranked_indices[:k]:
            c = self.chunks[i]
            out.append(Hit(cid=c.cid, section=c.section, title=c.title, text=c.text, score=round(s, 3)))

        if out and out[0].score < min_score:
            return []
        return out

    def get(self, section: str) -> Optional[Chunk]:
        return self._by_section.get(section.lstrip("§"))