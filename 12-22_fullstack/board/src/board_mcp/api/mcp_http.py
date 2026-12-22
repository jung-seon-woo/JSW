"""MCP를 HTTP(/mcp)로 내놓기. REST API와 같은 서버, 같은 데이터를 쓴다.

요청 → 토큰 확인(여기) → MCP 도구(server.py) → service.py → DB
"""

from mcp.server.transport_security import TransportSecuritySettings
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from ..server import build_http_server, http_user
from . import tokens
from .auth import bearer


class McpGateway:
    """/mcp 요청만 MCP 서버로 보내고 나머지는 FastAPI로 넘기는 미들웨어."""

    def __init__(self, app, mcp_app):
        self.app = app
        self.mcp_app = mcp_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].rstrip("/") != "/mcp":
            return await self.app(scope, receive, send)

        user_id = None
        header = Headers(scope=scope).get("authorization")
        if header:
            # 토큰을 보냈는데 틀렸다면 손님으로 넘기지 않고 알려준다. 헤더가 아예 없으면 읽기만 된다.
            token = bearer(header)
            user_id = await run_in_threadpool(tokens.find_user, token, ("mcp",)) if token else None
            if user_id is None:
                response = JSONResponse(
                    {"detail": "MCP 토큰이 틀렸거나 만료됐습니다. 웹 게시판의 'MCP 연결'에서 새로 만드세요."},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
                return await response(scope, receive, send)

        # 이 요청을 처리하는 동안만 유효한 값이라 다른 사람의 요청과 섞이지 않는다
        reset = http_user.set(user_id)
        try:
            await self.mcp_app({**scope, "path": "/mcp"}, receive, send)
        finally:
            http_user.reset(reset)


def build(hosts: list[str]):
    """(MCP 서버, ASGI 앱)을 만든다. stateless: 요청마다 독립이라 토큰도 매번 확인된다."""
    server = build_http_server()
    app = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=[h for host in hosts for h in (host, f"{host}:*")],
            allowed_origins=[f"{scheme}://{host}:*" for host in hosts for scheme in ("http", "https")],
        ),
    )
    return server, app
