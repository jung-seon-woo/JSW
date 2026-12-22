import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.agent import MAX_STEPS, Agent
from app.providers import (SKIP_SIGNATURE, AllUnavailable, BadRequest, ClaudeRelay, OpenAICompatible,
                           Router)
from app.store import Store
from app.tools import build_tools, run_tool

CALL = {"id": "c1", "type": "function", "function": {"name": "calculator", "arguments": '{"expression":"6*7"}'}}


def ok(content="", calls=None):
    msg = {"content": content} | ({"tool_calls": calls} if calls else {})
    return httpx.Response(200, json={"choices": [{"message": msg}]})


def provider(name, replies, key="k"):
    """replies를 차례로 돌려주는 가짜 서버. 받은 요청은 p.seen에 쌓인다."""
    replies, seen = iter(replies), []

    def handler(request):
        seen.append(json.loads(request.content))
        return next(replies)
    p = OpenAICompatible(name, "https://x.test/v1", key, "m", httpx.MockTransport(handler))
    p.seen = seen
    return p


class FakeRelay(ClaudeRelay):
    def __init__(self, enabled=True, limit=100):
        super().__init__(enabled, "haiku", limit)
        self._exe, self.runs = "claude", 0

    def _run(self, messages, tools):
        self.runs += 1
        return self._parse({"content": "relay", "tool_calls": []})


def ask(router, tmp_path, relay=True):
    return asyncio.run(Agent(router, Store(tmp_path / "t.db")).run("session-1", "hi", relay))


def test_gemini_first_and_signature_echoed(tmp_path):
    signed = CALL | {"extra_content": {"google": {"thought_signature": "SIG"}}}
    g, relay = provider("gemini", [ok(calls=[signed]), ok("42")]), FakeRelay()
    out = ask(Router([g, relay]), tmp_path)
    assert (out["answer"], out["provider"], relay.runs) == ("42", "gemini", 0)
    assert out["steps"][0]["result"] == "42"
    assert g.seen[1]["messages"][2]["tool_calls"][0] == signed
    assert "_provider" not in g.seen[1]["messages"][2]


def test_mid_turn_fallback_strips_foreign_signature(tmp_path):
    signed = CALL | {"extra_content": {"google": {"thought_signature": "SIG"}}}
    g = provider("gemini", [ok(calls=[signed]), httpx.Response(429, text="quota")])
    o = provider("openrouter", [ok("done")])
    assert ask(Router([g, o]), tmp_path)["provider"] == "openrouter"
    assert o.seen[0]["messages"][2]["tool_calls"] == [CALL]


def test_foreign_call_gets_skip_signature_for_gemini():
    p = provider("gemini", [])
    m = p._convert({"role": "assistant", "content": "", "tool_calls": [CALL], "_provider": "openrouter"})
    assert m["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == SKIP_SIGNATURE


@pytest.mark.parametrize("second", [
    httpx.Response(402, json={"error": {"code": 402, "message": "credits"}}),
    httpx.Response(200, json={"error": {"code": 402, "message": "credits"}}),
])
def test_relay_only_after_both_exhausted_and_cooldown(tmp_path, second):
    g, o = provider("gemini", [httpx.Response(429, text="PerDay")]), provider("openrouter", [second])
    router = Router([g, o, FakeRelay()])
    assert ask(router, tmp_path)["provider"] == "claude-code"
    assert ask(router, tmp_path)["provider"] == "claude-code"
    assert len(g.seen) == len(o.seen) == 1  # 쿨다운 동안 다시 부르지 않는다


def test_returns_to_gemini_after_cooldown(tmp_path):
    g = provider("gemini", [httpx.Response(429, text="slow"), ok("back")])
    router = Router([g, FakeRelay()])
    assert ask(router, tmp_path)["provider"] == "claude-code"
    router._blocked.clear()
    assert ask(router, tmp_path)["provider"] == "gemini"


def test_relay_refused_when_remote_disabled_or_over_limit(tmp_path):
    for relay, allowed in ((FakeRelay(), False), (FakeRelay(enabled=False), True), (FakeRelay(limit=0), True)):
        with pytest.raises(AllUnavailable):
            ask(Router([relay]), tmp_path, allowed)
        assert relay.runs == 0


def test_bad_request_is_not_hidden_by_relay(tmp_path):
    relay = FakeRelay()
    with pytest.raises(BadRequest):
        ask(Router([provider("gemini", [httpx.Response(400, text="bad schema")]), relay]), tmp_path)
    assert relay.runs == 0


def test_loop_stops(tmp_path):
    g = provider("gemini", [ok(calls=[CALL]) for _ in range(MAX_STEPS + 1)])
    out = ask(Router([g]), tmp_path)
    assert len(out["steps"]) == MAX_STEPS and "tools" not in g.seen[-1]


def test_tools(tmp_path):
    t = build_tools(Store(tmp_path / "t.db"))
    assert run_tool(t, "calculator", '{"expression":"2**10"}') == "1024"
    for bad in ("__import__('os')", "9**9**9"):
        assert run_tool(t, "calculator", json.dumps({"expression": bad})).startswith("오류")
    for url in ("http://127.0.0.1:8000", "http://192.168.0.1", "file:///c:/x"):
        assert run_tool(t, "read_webpage", json.dumps({"url": url})).startswith("오류: ValueError")
    run_tool(t, "save_note", '{"text":"우유 사기"}')
    assert "우유" in run_tool(t, "search_notes", '{"query":"우유"}')
    assert run_tool(t, "nope", "{}").startswith("오류")


@pytest.mark.parametrize("base,client,headers,local", [
    ("http://127.0.0.1:8000", "127.0.0.1", {}, True),
    ("http://127.0.0.1:8000", "192.168.0.9", {}, False),
    ("http://my.tunnel.dev", "127.0.0.1", {}, False),
    ("http://localhost:8000", "127.0.0.1", {"x-forwarded-for": "8.8.8.8"}, False),
])
def test_relay_gate(monkeypatch, tmp_path, base, client, headers, local):
    monkeypatch.setattr(main, "agent", Agent(Router([FakeRelay()]), Store(tmp_path / "t.db")))
    c = TestClient(main.app, base_url=base, client=(client, 1), headers=headers)
    r = c.post("/api/chat", json={"session": "session-1", "message": "hi"})
    assert r.status_code == (200 if local else 503)
