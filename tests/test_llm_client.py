"""GroqClient / backend selection - HTTP is mocked, no network or key needed."""
import pytest
import requests

from app.nlu import llm_client
from app.nlu.llm_client import GroqClient, NullClient, get_llm_client


class _Resp:
    text = ""

    def __init__(self, payload=None, status=200):
        self._payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")

    def json(self):
        return self._payload


def test_groq_without_key_is_unavailable_and_makes_no_call(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: pytest.fail("must not call the network"))
    c = GroqClient()
    assert c.available is False
    assert c.generate("sys", "hi") is None


def test_groq_parses_openai_style_reply_and_sends_expected_request(monkeypatch):
    seen = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, headers=headers, body=json)
        return _Resp({"choices": [{"message": {"content": '{"intent": "x"}'}}]})

    monkeypatch.setattr(llm_client.requests, "post", fake_post)
    c = GroqClient(api_key="k", model="m")
    assert c.generate("sys", "usr", max_tokens=50) == '{"intent": "x"}'
    assert seen["url"].endswith("/chat/completions")
    assert seen["headers"]["Authorization"] == "Bearer k"
    assert seen["body"]["temperature"] == 0 and seen["body"]["max_tokens"] == 50 and seen["body"]["model"] == "m"


@pytest.mark.parametrize("resp", [_Resp(status=429), _Resp({"unexpected": 1})])
def test_groq_rate_limit_or_bad_payload_falls_back_to_none(monkeypatch, resp):
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: resp)
    assert GroqClient(api_key="k").generate("s", "u") is None


def test_groq_strips_thinking_block(monkeypatch):
    reply = "<think>maybe {\"a\": 1}</think>\n{\"intent\": \"correct\"}"
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: _Resp({"choices": [{"message": {"content": reply}}]}))
    assert GroqClient(api_key="k").generate("s", "u") == '{"intent": "correct"}'


def test_groq_http_error_logs_status_and_returns_none(monkeypatch, caplog):
    class R(_Resp):
        text = '{"error": "model not found"}'
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: R(status=404))
    with caplog.at_level("WARNING", logger="claimbot.llm"):
        assert GroqClient(api_key="k").generate("s", "u") is None
    assert "HTTP 404" in caplog.text


def test_groq_network_error_falls_back_to_none(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(llm_client.requests, "post", boom)
    assert GroqClient(api_key="k").generate("s", "u") is None


def test_backend_selection():
    assert isinstance(get_llm_client("groq"), GroqClient)
    assert isinstance(get_llm_client("none"), NullClient)
    assert isinstance(get_llm_client("something-else"), NullClient)
