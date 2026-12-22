"""게시판 백엔드 (FastAPI). REST API와 MCP를 한 서버에서 내놓는다.

실행: uv run board-api   → http://127.0.0.1:8100/docs

    웹 (React)  ─┐
    앱 (Expo)   ─┼─ /api/v1 ─┐
    AI (Claude) ─── /mcp ────┴─▶ service.py ─▶ SQLite

- routes.py: REST 주소 / schemas.py: 요청·응답 모양 / auth.py: 누구인지 확인
- tokens.py: 로그인·MCP 토큰 / mcp_http.py: MCP를 HTTP로 연결
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import service
from ..record import recordings_dir
from ..web import LLMS_TXT, MEDIA_RE, agent_prompt
from . import mcp_http, tokens
from .routes import router

FRONTEND = Path(__file__).resolve().parents[3] / "frontend" / "dist"

# 받아 줄 주소. 10.0.2.2는 안드로이드 에뮬레이터에서 본 내 컴퓨터다.
# 다른 사이트가 자기 도메인을 127.0.0.1로 돌려 접근하는 공격(DNS rebinding)을 막는다.
DEFAULT_HOSTS = ["127.0.0.1", "localhost", "10.0.2.2"]


def create_app() -> FastAPI:
    hosts = DEFAULT_HOSTS + [h.strip() for h in os.environ.get("BOARD_ALLOWED_HOSTS", "").split(",") if h.strip()]
    mcp_server, mcp_app = mcp_http.build(hosts)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        tokens.init()
        async with mcp_server.session_manager.run():
            yield

    app = FastAPI(title="우리게시판 API", version="1.0.0", lifespan=lifespan)
    app.include_router(router)

    # 나중에 추가한 미들웨어가 먼저 실행된다: 주소 확인 → /mcp 갈림길 → REST API
    app.add_middleware(mcp_http.McpGateway, mcp_app=mcp_app)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.exception_handler(service.BoardError)
    def board_error(request: Request, e: service.BoardError):
        detail = str(e)
        if isinstance(e, service.LoginError) and "login 도구" in detail:
            detail = "로그인이 필요합니다."  # 원래 문구는 MCP 도구 안내라 화면에는 맞지 않는다
        return JSONResponse({"detail": detail}, status_code=e.status)

    @app.exception_handler(RequestValidationError)
    def invalid(request: Request, e: RequestValidationError):
        fields = ", ".join(dict.fromkeys(str(err["loc"][-1]) for err in e.errors()))
        return JSONResponse({"detail": f"입력값이 올바르지 않습니다: {fields}"}, status_code=422)

    # ---------- AI 에이전트용 문서, 녹화 영상 ----------

    @app.get("/llms.txt", include_in_schema=False)
    def llms_txt():
        if not LLMS_TXT.is_file():
            raise HTTPException(404)
        return PlainTextResponse(LLMS_TXT.read_text(encoding="utf-8"))

    @app.get("/agent-prompt.txt", include_in_schema=False)
    def agent_prompt_txt(request: Request):
        return PlainTextResponse(agent_prompt(str(request.base_url)))

    @app.get("/media/{name}", include_in_schema=False)
    def media(name: str):
        path = recordings_dir() / name
        if not MEDIA_RE.fullmatch(f"/media/{name}") or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)

    # ---------- 웹 화면 (frontend에서 npm run build 한 결과) ----------

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str):
        if path.startswith(("api/", "media/")):
            raise HTTPException(404, "없는 주소입니다.")
        if not FRONTEND.is_dir():
            raise HTTPException(404, "웹 화면이 아직 없습니다. frontend 폴더에서 npm install 후 npm run build 하세요.")
        file = (FRONTEND / path).resolve()
        if file.is_relative_to(FRONTEND) and file.is_file():
            return FileResponse(file)
        # /post/3 같은 주소는 파일이 아니라 React가 처리하는 화면이다
        return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-cache"})

    return app


def main() -> None:
    import uvicorn

    host = os.environ.get("BOARD_API_HOST", "127.0.0.1")
    port = int(os.environ.get("BOARD_API_PORT", "8100"))
    print(f"게시판: http://{host}:{port}   API 문서: /docs   MCP: /mcp   (데이터: {service.db_path()})", flush=True)
    uvicorn.run(create_app(), host=host, port=port)
