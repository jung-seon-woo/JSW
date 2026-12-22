"""에이전트가 쓰는 도구. 새 도구는 build_tools()에 한 줄 추가하면 된다."""
import ast
import ipaddress
import json
import operator
import re
import socket
from dataclasses import dataclass
from datetime import datetime
from html import unescape
from typing import Callable

import httpx

from .store import Store


@dataclass
class Tool:
    name: str
    description: str
    properties: dict
    run: Callable[..., object]

    def schema(self) -> dict:
        return {"type": "function", "function": {
            "name": self.name, "description": self.description,
            "parameters": {"type": "object", "properties": self.properties,
                           "required": list(self.properties)}}}


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
       ast.USub: operator.neg, ast.UAdd: operator.pos}


def calculate(expression: str) -> str:
    if len(expression) > 300:
        raise ValueError("식이 너무 깁니다")

    def ev(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
                raise ValueError("거듭제곱이 너무 큽니다")
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        raise ValueError("숫자와 + - * / // % ** 괄호만 쓸 수 있습니다")

    return str(ev(ast.parse(expression, mode="eval").body))


def _check_public(url: httpx.URL) -> None:
    """모델이 공유기나 내부 서버 주소를 읽지 못하게 막는다."""
    if url.scheme not in ("http", "https") or not url.host:
        raise ValueError("http/https 주소만 읽을 수 있습니다")
    for info in socket.getaddrinfo(url.host, url.port or 443, type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError("내부 네트워크 주소는 읽을 수 없습니다")


def read_webpage(url: str) -> str:
    target = httpx.URL(url)
    with httpx.Client(timeout=15, follow_redirects=False, trust_env=False,
                      headers={"User-Agent": "Mozilla/5.0 (compatible; agent-service)"}) as client:
        for _ in range(5):
            _check_public(target)
            with client.stream("GET", target) as r:
                if r.is_redirect:
                    target = r.next_request.url
                    continue
                r.raise_for_status()
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > 2_000_000:
                        break
                html = body.decode(r.encoding or "utf-8", "replace")
                break
        else:
            raise ValueError("리디렉션이 너무 많습니다")
    html = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", html)
    text = re.sub(r"\s+", " ", unescape(re.sub(r"(?s)<[^>]+>", " ", html))).strip()
    return text[:8000]


def build_tools(store: Store) -> dict[str, Tool]:
    string = {"type": "string"}
    tools = [
        Tool("get_current_time", "현재 날짜, 시각, 요일을 알려준다.", {},
             lambda: datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z %A")),
        Tool("calculator", "사칙연산과 거듭제곱을 정확히 계산한다.",
             {"expression": string | {"description": "예: (12.5 + 3) * 4"}}, calculate),
        Tool("read_webpage", "공개 웹페이지의 본문 텍스트를 읽는다.",
             {"url": string | {"description": "https://로 시작하는 주소"}}, read_webpage),
        Tool("save_note", "사용자가 기억해 달라고 한 내용을 메모로 저장한다.", {"text": string},
             lambda text: {"saved_id": store.add_note(text)}),
        Tool("search_notes", "저장한 메모를 검색한다. 빈 문자열이면 최근 메모를 돌려준다.",
             {"query": string}, store.find_notes),
    ]
    return {t.name: t for t in tools}


def run_tool(tools: dict[str, Tool], name: str, arguments: str) -> str:
    """오류도 문자열로 돌려줘서 모델이 스스로 고칠 수 있게 한다."""
    try:
        if name not in tools:
            raise ValueError(f"없는 도구: {name}")
        result = tools[name].run(**json.loads(arguments or "{}"))
        return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)
    except Exception as e:
        return f"오류: {type(e).__name__}: {e}"
