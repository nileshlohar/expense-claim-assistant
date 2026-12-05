"""M3 - policy retrieval returns the right clause with a citation."""
import pytest

from app.backend.policy_rag import PolicyIndex, load_chunks, stem


@pytest.fixture(scope="module")
def index():
    return PolicyIndex(dense=False)


def test_chunking_produces_stable_citations():
    cids = {c.cid for c in load_chunks()}
    assert {"§1.2", "§3.2", "§5.1", "§10.3"} <= cids and len(cids) >= 30


def test_stemmer():
    assert stem("travelling") == "travel" and stem("meals") == "meal" and stem("limits") == "limit"


@pytest.mark.parametrize("query,expected", [
    ("What is the meal limit when travelling?", "§3.2"),
    ("can I claim alcohol", "§3.3"),
    ("how many days do I have to submit a claim", "§1.2"),
    ("hotel limit per night", "§5.1"),
    ("do I need a receipt for a cab", "§4.2"),
    ("who approves a claim above 25000", "§10.3"),
    ("client dinner attendees names", "§6.2"),
    ("do I need approval for a training course", "§9.1"),
    ("train ticket limit", "§4.4"),
])
def test_expected_clause_in_top3(index, query, expected):
    hits = index.search(query, k=3)
    assert expected in [h.cid for h in hits], [h.cid for h in hits]


def test_irrelevant_query_returns_nothing(index):
    assert index.search("what is the capital of france", k=3) == []
    assert index.search("???", k=3) == []
