"""Policy retrieval for grounded, citation-aware answers (module M3; course L6-L8).

Pipeline:  policy.md --clause chunking--> BM25 (lexical) [+ optional dense embeddings, fused with RRF]
           --> heuristic re-ranker (title overlap + category boost) --> top-k hits with § citations.

Dense retrieval is optional and OFF by default so the project runs with zero model downloads:
set RAG_DENSE=1 and install requirements-llm.txt to enable `sentence-transformers/all-MiniLM-L6-v2`.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Optional

from rank_bm25 import BM25Okapi

from app.config import DATA_DIR

_CLAUSE = re.compile(r"^- \*\*§(\d+\.\d+)\s+([^*]+?)\*\*\s*(.+)$")
_HEADING = re.compile(r"^## (\d+)\.\s+(.+)$")

_STOP = {
    "the", "a", "an", "is", "are", "of", "to", "for", "in", "on", "and", "or", "be", "it", "can", "i", "my", "me",
    "what", "how", "do", "does", "this", "that", "with", "when", "if", "at", "as", "by", "from", "any", "there",
    "should", "will", "would", "am", "was", "were", "have", "has", "not", "than", "up", "per", "its",
}

# query-term -> policy heading words that deserve a rerank boost
_CATEGORY_HINTS = {
    "meal": "meals", "lunch": "meals", "dinner": "meals", "breakfast": "meals", "food": "meals", "alcohol": "meals",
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
    """Very small suffix stripper: meals->meal, travelling->travel, limits->limit, reimbursable stays."""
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
            heading = h.group(2)
            continue
        m = _CLAUSE.match(line)
        if m:
            chunks.append(Chunk(section=m.group(1), title=m.group(2).strip().rstrip("."), text=m.group(3).strip(), heading=heading))
    return chunks


class PolicyIndex:
    def __init__(self, path=None, dense: Optional[bool] = None):
        self.chunks = load_chunks(path)
        self._bm25 = BM25Okapi([tokenize(c.full_text + " " + c.heading) for c in self.chunks])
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
        return sorted(range(len(sims)), key=lambda i: -sims[i])

    # ---- search ---------------------------------------------------------------------
    def search(self, query: str, k: int = 3, min_score: float = 0.5) -> list[Hit]:
        q_tokens = tokenize(query)
        if not q_tokens:
            return []
        scores = list(self._bm25.get_scores(q_tokens))
        lexical_rank = sorted(range(len(scores)), key=lambda i: -scores[i])

        fused = {i: 0.0 for i in range(len(self.chunks))}
        if self._dense is not None:  # reciprocal-rank fusion of the two rankings
            for rank_list in (lexical_rank, self._dense_rank(query)):
                for r, i in enumerate(rank_list):
                    fused[i] += 1.0 / (60 + r)
            base = {i: fused[i] * 60 for i in fused}           # ~0..2 scale
        else:
            top = max(scores) or 1.0
            base = {i: scores[i] / top for i in range(len(scores))}  # 0..1 scale

        # heuristic re-ranker: title overlap + category-heading boost
        q_set = set(q_tokens)
        hint_headings = {_CATEGORY_HINTS[t] for t in q_set if t in _CATEGORY_HINTS}
        reranked: dict[int, float] = {}
        for i, c in enumerate(self.chunks):
            s = base[i]
            if s <= 0:
                continue
            s += 0.25 * len(q_set & set(tokenize(c.title))) / max(1, len(set(tokenize(c.title))))
            if any(h in c.heading.lower() or h in c.title.lower() for h in hint_headings):
                s += 0.3
            reranked[i] = s

        out = []
        for i, s in sorted(reranked.items(), key=lambda kv: -kv[1])[:k]:
            raw = scores[i]
            if raw <= 0 and self._dense is None:
                continue
            c = self.chunks[i]
            out.append(Hit(cid=c.cid, section=c.section, title=c.title, text=c.text, score=round(s, 3)))
        if out and out[0].score < min_score:
            return []
        return out

    def get(self, section: str) -> Optional[Chunk]:
        section = section.lstrip("§")
        return next((c for c in self.chunks if c.section == section), None)
