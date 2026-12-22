"""LLM 제공자와 폴백 순서: Gemini -> OpenRouter -> (임시) 로컬 Claude Code.

대화 기록은 OpenAI chat 형식으로 통일한다. assistant 메시지의 `_provider`에
만든 곳을 적어 두고, 다른 제공자로 보낼 때 그 제공자 형식에 맞게 고친다.
"""
import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from collections import deque
from pathlib import Path

import httpx

log = logging.getLogger("agent.llm")

# 다른 모델이 만든 도구 호출을 Gemini 3에 보낼 때 쓰는, 문서에 나온 서명 검증 생략 값
SKIP_SIGNATURE = "skip_thought_signature_validator"


class Unavailable(Exception):
    """한도 소진, 인증 실패, 장애. cooldown초 동안 건너뛰고 다음 제공자로 넘어간다."""

    def __init__(self, reason: str, cooldown: float):
        super().__init__(reason)
        self.cooldown = cooldown


class BadRequest(Exception):
    """요청 자체가 잘못됨. 다른 제공자로 넘기면 버그가 가려지므로 바로 알린다."""


class AllUnavailable(Exception):
    pass


class OpenAICompatible:
    is_relay = False

    def __init__(self, name: str, base_url: str, key: str, model: str, transport=None):
        self.name, self.model, self._key = name, model, key
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._transport = transport

    def problem(self) -> str | None:
        return None if self._key else "API 키 없음"

    def _convert(self, message: dict) -> dict:
        out = {k: v for k, v in message.items() if not k.startswith("_")}
        if not out.get("tool_calls") or message.get("_provider") == self.name:
            return out
        calls = [{k: v for k, v in c.items() if k != "extra_content"} for c in out["tool_calls"]]
        if self.name == "gemini":
            calls[0]["extra_content"] = {"google": {"thought_signature": SKIP_SIGNATURE}}
        return out | {"tool_calls": calls}

    async def complete(self, messages: list[dict], tools: list[dict]) -> dict:
        payload = {"model": self.model, "messages": [self._convert(m) for m in messages]}
        if tools:
            payload["tools"] = tools
        try:
            async with httpx.AsyncClient(timeout=90, transport=self._transport) as client:
                r = await client.post(self._url, json=payload,
                                      headers={"Authorization": f"Bearer {self._key}"})
        except httpx.HTTPError as e:
            raise Unavailable(f"연결 실패 ({type(e).__name__})", 30) from e
        if r.status_code != 200:
            self._raise(r.status_code, r.text, r.headers)
        try:
            data = r.json()
        except ValueError as e:
            raise Unavailable("JSON이 아닌 응답", 30) from e
        # OpenRouter는 HTTP 200 본문에 오류를 담아 보내기도 한다
        choice = (data.get("choices") or [{}])[0]
        error = data.get("error") or choice.get("error")
        if error:
            code = error.get("code")
            self._raise(code if isinstance(code, int) else 502, json.dumps(error), r.headers)
        msg = choice.get("message") or {}
        if not msg.get("content") and not msg.get("tool_calls"):
            raise Unavailable(f"빈 응답 (finish_reason={choice.get('finish_reason')})", 0)
        result = {"role": "assistant", "content": msg.get("content") or "",
                  "_provider": self.name, "_model": data.get("model") or self.model}
        if msg.get("tool_calls"):
            result["tool_calls"] = msg["tool_calls"]
        return result

    def _raise(self, status: int, body: str, headers) -> None:
        log.warning("%s HTTP %s: %s", self.name, status, body[:500])
        if status == 402:
            retry = _seconds(headers.get("retry-after"))
            raise Unavailable("크레딧 소진 (402)", retry or 3600)
        if status == 429:
            if re.search(r"per.?day", body, re.I):
                raise Unavailable("하루 한도 소진 (429)", 3600)
            m = re.search(r'"retryDelay":\s*"([\d.]+)s"', body)
            reset = _seconds(headers.get("x-ratelimit-reset"))
            wait = (_seconds(headers.get("retry-after")) or (float(m[1]) if m else None)
                    or (reset / 1000 - time.time() if reset else None) or 60)
            raise Unavailable("호출 한도 초과 (429)", min(max(wait, 1), 3600))
        if status in (401, 403) or (status == 400 and re.search(r"api.?key", body, re.I)):
            raise Unavailable(f"키 인증 실패 또는 권한 없음 ({status})", 600)
        if status == 404:
            raise Unavailable(f"모델을 찾을 수 없음: {self.model} (404)", 600)
        if status == 408 or status >= 500:
            raise Unavailable(f"서버 오류 ({status})", 30)
        raise BadRequest(f"{self.name} 요청 오류 ({status}): {body[:300]}")


def _seconds(value: str | None) -> float | None:
    try:
        return float(value) if value else None
    except ValueError:
        return None


RELAY_SCHEMA = json.dumps({
    "type": "object",
    "properties": {
        "content": {"type": "string"},
        "tool_calls": {"type": "array", "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "arguments_json": {"type": "string"}},
            "required": ["name", "arguments_json"],
        }},
    },
    "required": ["content", "tool_calls"],
})

RELAY_RULES = """
You write the next assistant message for an agent application. The conversation arrives as JSON.
Your only output channel is the structured output with two fields: content and tool_calls.

The host functions listed below are NOT tools you can invoke yourself. Trying to invoke them directly
always fails. To use one, request it as data: add {"name": ..., "arguments_json": "<JSON object string>"}
to the tool_calls field, leave content empty, and finish. The host then runs it and sends you the
conversation again with the result as a role "tool" message. The functions are working; never say one
failed or is unavailable unless a role "tool" message shows an error.
You may request several at once. When no function is needed, answer in content with tool_calls empty.

Example output requesting a function:
{"content": "", "tool_calls": [{"name": "some_function", "arguments_json": "{\\"key\\": \\"value\\"}"}]}

Host functions:
"""
RELAY_REMINDER = ("\n\nWrite the next assistant message as structured output. If a host function is needed, "
                  "request it in the tool_calls field; do not invoke it directly.")


class ClaudeRelay:
    """로컬 Claude Code를 텍스트 모델로만 쓴다. Claude Code 자체 도구, MCP, 설정은 모두 끈다."""
    name, is_relay = "claude-code", True

    def __init__(self, enabled: bool, model: str, daily_limit: int):
        self.enabled, self.model, self.daily_limit = enabled, model, daily_limit
        self._exe = shutil.which("claude")
        self._calls: deque[float] = deque()
        self._lock = asyncio.Lock()  # 한 번에 하나씩만 실행

    def problem(self) -> str | None:
        if not self.enabled:
            return "꺼짐 (CLAUDE_RELAY=0)"
        return None if self._exe else "claude 명령을 찾을 수 없음"

    async def complete(self, messages: list[dict], tools: list[dict]) -> dict:
        async with self._lock:
            now = time.time()
            while self._calls and now - self._calls[0] > 86400:
                self._calls.popleft()
            if len(self._calls) >= self.daily_limit:
                raise Unavailable(f"릴레이 하루 상한 {self.daily_limit}회 도달", 600)
            self._calls.append(now)
            return await asyncio.to_thread(self._run, messages, tools)

    def _run(self, messages: list[dict], tools: list[dict]) -> dict:
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        system += "\n" + RELAY_RULES + json.dumps([t["function"] for t in tools], ensure_ascii=False)
        history = [{k: ([{kk: vv for kk, vv in c.items() if kk != "extra_content"} for c in v]
                        if k == "tool_calls" else v)
                    for k, v in m.items() if not k.startswith("_")}
                   for m in messages if m["role"] != "system"]
        # API 키가 환경에 있으면 구독이 아니라 API 요금으로 청구되므로 뺀다
        env = {k: v for k, v in os.environ.items()
               if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE")}
        with tempfile.TemporaryDirectory(prefix="agent-relay-", ignore_cleanup_errors=True) as work:
            prompt_file = Path(work) / "system.txt"
            prompt_file.write_text(system, encoding="utf-8")
            cmd = [self._exe, "-p", "--model", self.model, "--tools", "", "--strict-mcp-config",
                   "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
                   "--output-format", "json", "--json-schema", RELAY_SCHEMA,
                   "--system-prompt-file", str(prompt_file)]
            try:
                p = subprocess.run(cmd, input=json.dumps(history, ensure_ascii=False) + RELAY_REMINDER,
                                   cwd=work, env=env,
                                   capture_output=True, text=True, encoding="utf-8", timeout=180)
                data = json.loads(p.stdout)
            except subprocess.TimeoutExpired as e:
                raise Unavailable("Claude Code 응답 시간 초과", 30) from e
            except (OSError, ValueError) as e:
                raise Unavailable("Claude Code 실행 실패", 60) from e
        if data.get("is_error") or not isinstance(data.get("structured_output"), dict):
            text = str(data.get("result") or data.get("subtype"))[:200]
            raise Unavailable(f"Claude Code 오류: {text}", 900 if "limit" in text.lower() else 60)
        return self._parse(data["structured_output"])

    def _parse(self, out: dict) -> dict:
        msg = {"role": "assistant", "content": out.get("content") or "",
               "_provider": self.name, "_model": self.model}
        if out.get("tool_calls"):
            msg["tool_calls"] = [
                {"id": f"call_{uuid.uuid4().hex[:12]}", "type": "function",
                 "function": {"name": c["name"], "arguments": c["arguments_json"]}}
                for c in out["tool_calls"]]
        elif not msg["content"]:
            raise Unavailable("빈 응답", 0)
        return msg


class Router:
    def __init__(self, providers: list):
        self.providers = providers
        self._blocked: dict[str, tuple[float, str]] = {}

    def _skip_reason(self, p, allow_relay: bool) -> str | None:
        if p.is_relay and not allow_relay:
            return "이 PC에서 직접 접속할 때만 사용"
        if problem := p.problem():
            return problem
        until, reason = self._blocked.get(p.name, (0, ""))
        left = until - time.time()
        return f"{reason}, {int(left) + 1}초 뒤 재시도" if left > 0 else None

    def status(self, allow_relay: bool) -> list[dict]:
        return [{"name": p.name, "model": p.model, "unavailable": self._skip_reason(p, allow_relay)}
                for p in self.providers]

    async def complete(self, messages: list[dict], tools: list[dict], allow_relay: bool) -> dict:
        reasons = []
        for p in self.providers:
            reason = self._skip_reason(p, allow_relay)
            if reason is None:
                try:
                    return await p.complete(messages, tools)
                except Unavailable as e:
                    reason = str(e)
                    self._blocked[p.name] = (time.time() + e.cooldown, reason)
                    log.warning("%s 사용 불가, 다음으로 전환: %s", p.name, reason)
            reasons.append(f"{p.name}: {reason}")
        raise AllUnavailable("쓸 수 있는 LLM이 없습니다. " + " / ".join(reasons))


def from_env() -> Router:
    env = os.environ.get
    return Router([
        OpenAICompatible("gemini", "https://generativelanguage.googleapis.com/v1beta/openai",
                         env("GEMINI_API_KEY", "").strip(), env("GEMINI_MODEL") or "gemini-3.8-flash"),
        OpenAICompatible("openrouter", "https://openrouter.ai/api/v1",
                         env("OPENROUTER_API_KEY", "").strip(), env("OPENROUTER_MODEL") or "openrouter/free"),
        ClaudeRelay(env("CLAUDE_RELAY", "0").strip() == "1", env("CLAUDE_RELAY_MODEL") or "haiku",
                    int(env("CLAUDE_RELAY_DAILY_LIMIT") or 100)),
    ])
