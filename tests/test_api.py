"""M4 - FastAPI contract tests (in-process via TestClient, fresh in-memory DB)."""
import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.factory import build_manager


@pytest.fixture
def client():
    return TestClient(create_app(build_manager(":memory:")))


def chat(client, message, **kw):
    r = client.post("/chat", json={"message": message, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["llm_backend"] == "none" and body["today"] == "2026-12-05"


def test_multi_turn_session_over_http(client):
    r1 = chat(client, "I took a taxi yesterday for Rs 2000, receipt R-1001, for a client visit", employee_id="E1001")
    sid = r1["session_id"]
    assert r1["stage"] == "CONFIRMING" and r1["assessment"]["total_reimbursable_inr"] == 2000
    r2 = chat(client, "yes", session_id=sid)
    assert r2["stage"] == "SUBMITTED" and "C-000001" in r2["reply"]
    assert client.get("/claims/C-000001").json()["status"] == "SUBMITTED"
    st = client.get(f"/session/{sid}").json()
    assert st["employee_id"] == "E1001" and len(st["turns"]) == 4


def test_policy_answer_includes_citations(client):
    r = chat(client, "what is the meal limit when travelling?")
    assert r["intent"] == "ask_policy" and "§3.2" in r["citations"]


def test_reset_session(client):
    sid = chat(client, "taxi 450 yesterday", employee_id="E1001")["session_id"]
    assert client.post(f"/session/{sid}/reset").json()["stage"] == "GREETING"
    assert client.get(f"/session/{sid}").json()["claim"]["items"] == []


def test_policy_search_endpoint(client):
    hits = client.get("/policy/search", params={"q": "hotel limit per night"}).json()["hits"]
    assert hits and hits[0]["cid"] == "§5.1"


def test_not_found_and_validation_errors(client):
    assert client.get("/session/nope").status_code == 404
    assert client.get("/claims/C-999999").status_code == 404
    assert client.post("/session/nope/reset").status_code == 404
    assert client.post("/chat", json={"message": "x" * 1500}).status_code == 422
    assert client.post("/chat", json={"message": "hi", "employee_id": "bad-id"}).status_code == 422
    assert client.post("/chat", json={}).status_code == 422


def test_control_characters_are_stripped(client):
    r = chat(client, "taxi\x00 450\x07 yesterday", employee_id="E1001")
    assert r["claim"]["items"][0]["amount"] == 450


def test_timing_header_present(client):
    assert "x-process-time-ms" in client.get("/health").headers
