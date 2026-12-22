import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .agent import Agent
from .providers import AllUnavailable, BadRequest, from_env
from .store import Store

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

app = FastAPI(title="Agent Service")
agent = Agent(from_env(), Store(ROOT / "agent.db"), os.environ.get("AGENT_MODE") or "counsel")


class ChatIn(BaseModel):
    session: str = Field(min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=8000)


def is_local(request: Request) -> bool:
    """릴레이는 이 PC에서 직접 연 화면에서만 허용한다. 터널이나 프록시를 거친 접속은 제외한다."""
    proxied = any(h in request.headers for h in ("x-forwarded-for", "forwarded", "x-real-ip"))
    return (not proxied and request.client is not None
            and request.client.host in ("127.0.0.1", "::1")
            and request.url.hostname in ("127.0.0.1", "localhost", "::1"))


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/profile")
def profile():
    return agent.profile.public()


@app.get("/api/status")
def status(request: Request):
    return agent.router.status(is_local(request))


@app.post("/api/chat")
async def chat(body: ChatIn, request: Request):
    if len(body.message) > agent.profile.max_chars:
        raise HTTPException(422, f"질문은 {agent.profile.max_chars}자 이내로 줄여 주세요.")
    try:
        return await agent.run(body.session, body.message, is_local(request))
    except AllUnavailable as e:
        raise HTTPException(503, str(e))
    except BadRequest as e:
        raise HTTPException(502, str(e))


@app.get("/api/sessions/{session}")
def history(session: str):
    return [{"role": m["role"], "content": m["content"], "provider": m.get("_provider")}
            for m in agent.store.history(agent.key(session))
            if m["role"] in ("user", "assistant") and m["content"]]
