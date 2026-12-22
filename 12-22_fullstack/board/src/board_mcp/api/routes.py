"""REST API 주소 목록. 실제 규칙은 모두 service.py에 있고 여기서는 연결만 한다.

설계 규칙
- 주소는 명사(posts), 동작은 HTTP 메서드(GET 조회, POST 만들기, PATCH 고치기, DELETE 지우기)
- 추천·고정·정지처럼 켜고 끄는 상태는 PUT(켜기)·DELETE(끄기). 여러 번 보내도 결과가 같다
- GET은 아무것도 바꾸지 않는다. 조회수는 POST /posts/{id}/views 로 따로 올린다
- 오류는 항상 {"detail": "한국어 안내"}
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from .. import service
from ..record import recordings_dir
from ..web import MEDIA_RE
from . import schemas as s
from . import tokens
from .auth import COOKIE, LoginId, Token, UserId, set_cookie

CREATED = status.HTTP_201_CREATED
NO_CONTENT = status.HTTP_204_NO_CONTENT

router = APIRouter(prefix="/api/v1")


# ---------- 계정 ----------

def _start_session(user: dict, mode: str, response: Response) -> dict:
    if mode == "cookie":
        set_cookie(response, tokens.create(user["id"], "web")["token"])
        return {"user": user}
    return {"user": user, "token": tokens.create(user["id"], "app")["token"]}


@router.post("/auth/register", status_code=CREATED, tags=["계정"], summary="가입하고 바로 로그인")
def register(data: s.Credentials, response: Response) -> s.Session:
    return _start_session(service.register(data.username, data.password), data.session, response)


@router.post("/auth/login", tags=["계정"], summary="로그인")
def login(data: s.Credentials, response: Response) -> s.Session:
    return _start_session(service.authenticate(data.username, data.password), data.session, response)


@router.post("/auth/logout", status_code=NO_CONTENT, tags=["계정"], summary="로그아웃 (토큰 폐기)")
def logout(token: Token, response: Response) -> None:
    if token:
        tokens.revoke(token)
    response.delete_cookie(COOKIE)


@router.get("/auth/me", tags=["계정"], summary="지금 로그인한 사용자 (손님이면 null)")
def me(user_id: UserId) -> s.Me:
    data = service.whoami(user_id)
    return {"user": data if data["logged_in"] else None}


@router.get("/auth/mcp-tokens", tags=["MCP 연결"], summary="내 MCP 토큰 목록")
def list_mcp_tokens(user_id: LoginId) -> list[s.TokenInfo]:
    return tokens.list_mcp(user_id)


@router.post("/auth/mcp-tokens", status_code=CREATED, tags=["MCP 연결"], summary="MCP 토큰 만들기 (토큰은 이때만 보임)")
def create_mcp_token(data: s.TokenCreate, user_id: LoginId) -> s.TokenCreated:
    return tokens.create(user_id, "mcp", data.name)


@router.delete("/auth/mcp-tokens/{token_id}", status_code=NO_CONTENT, tags=["MCP 연결"], summary="MCP 연결 해제")
def delete_mcp_token(token_id: int, user_id: LoginId) -> None:
    tokens.delete_mcp(user_id, token_id)


# ---------- 게시판 ----------

def _board(b: dict) -> dict:
    return {**b, "name": b["board"], "admin_only": b["write"] == "관리자만"}


@router.get("/boards", tags=["게시판"], summary="게시판 목록")
def list_boards(user_id: UserId) -> list[s.Board]:
    return [_board(b) for b in service.list_boards(user_id)]


@router.post("/boards", status_code=CREATED, tags=["관리자"], summary="게시판 만들기")
def create_board(data: s.BoardCreate, user_id: UserId) -> s.Board:
    return _board(service.create_board(user_id, data.name, data.description, data.admin_only))


# ---------- 글 ----------

def _post(post: dict) -> dict:
    names = dict.fromkeys(MEDIA_RE.findall(post["content"]))
    return {**post, "videos": [f"/media/{n}" for n in names if (recordings_dir() / n).is_file()]}


@router.get("/posts", tags=["글"], summary="글 목록·검색 (고정글 먼저, 최신순)")
def list_posts(
    user_id: UserId,
    board: str | None = None,
    q: Annotated[str, Query(description="제목·내용·작성자 검색어")] = "",
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=service.MAX_PAGE_SIZE)] = 15,
) -> s.PostPage:
    if q.strip():
        return service.search_posts(user_id, q, board, page, page_size)
    return service.list_posts(user_id, board, page, page_size)


@router.post("/posts", status_code=CREATED, tags=["글"], summary="글쓰기")
def create_post(data: s.PostCreate, user_id: UserId) -> s.Post:
    return _post(service.create_post(user_id, data.title, data.content, data.board))


@router.get("/posts/{post_id}", tags=["글"], summary="글 읽기 (댓글 포함)")
def get_post(post_id: int, user_id: UserId) -> s.Post:
    return _post(service.get_post(user_id, post_id, count_view=False))


@router.patch("/posts/{post_id}", tags=["글"], summary="글 고치기 (작성자)")
def update_post(post_id: int, data: s.PostUpdate, user_id: UserId) -> s.Post:
    return _post(service.update_post(user_id, post_id, data.title, data.content))


@router.delete("/posts/{post_id}", status_code=NO_CONTENT, tags=["글"], summary="글 지우기 (작성자·관리자)")
def delete_post(post_id: int, user_id: UserId) -> None:
    service.delete_post(user_id, post_id)


@router.post("/posts/{post_id}/views", status_code=NO_CONTENT, tags=["글"], summary="조회수 올리기 (자기 글은 안 오름)")
def add_view(post_id: int, user_id: UserId) -> None:
    service.get_post(user_id, post_id, count_view=True)


@router.put("/posts/{post_id}/like", tags=["글"], summary="추천")
def like(post_id: int, user_id: UserId) -> s.LikeState:
    return service.set_like(user_id, post_id, True)


@router.delete("/posts/{post_id}/like", tags=["글"], summary="추천 취소")
def unlike(post_id: int, user_id: UserId) -> s.LikeState:
    return service.set_like(user_id, post_id, False)


@router.put("/posts/{post_id}/pin", tags=["관리자"], summary="글 고정")
def pin(post_id: int, user_id: UserId) -> s.PinState:
    return service.pin_post(user_id, post_id, True)


@router.delete("/posts/{post_id}/pin", tags=["관리자"], summary="글 고정 풀기")
def unpin(post_id: int, user_id: UserId) -> s.PinState:
    return service.pin_post(user_id, post_id, False)


@router.post("/posts/{post_id}/restore", tags=["관리자"], summary="지운 글 되살리기")
def restore(post_id: int, user_id: UserId) -> s.Post:
    return _post(service.restore_post(user_id, post_id))


# ---------- 댓글 ----------

@router.post("/posts/{post_id}/comments", status_code=CREATED, tags=["댓글"], summary="댓글 쓰기")
def add_comment(post_id: int, data: s.CommentCreate, user_id: UserId) -> s.CommentCreated:
    return service.add_comment(user_id, post_id, data.content)


@router.delete("/comments/{comment_id}", status_code=NO_CONTENT, tags=["댓글"], summary="댓글 지우기 (작성자·관리자)")
def delete_comment(comment_id: int, user_id: UserId) -> None:
    service.delete_comment(user_id, comment_id)


# ---------- 신고·관리 ----------

@router.post("/reports", status_code=CREATED, tags=["신고"], summary="글·댓글 신고 (3명이면 자동 숨김)")
def report(data: s.ReportCreate, user_id: UserId) -> s.ReportCreated:
    r = service.report(user_id, data.target_type, data.target_id, data.reason)
    return {**r, "auto_hidden": "auto_hidden" in r}


@router.get("/reports", tags=["관리자"], summary="신고 목록")
def list_reports(
    user_id: UserId, status: Literal["open", "hidden", "dismissed"] = "open"
) -> list[s.ReportGroup]:
    return service.list_reports(user_id, status)


@router.post("/reports/resolve", tags=["관리자"], summary="신고 처리 (hide 숨김, dismiss 기각)")
def resolve_report(data: s.ReportResolve, user_id: UserId) -> s.ReportResolved:
    return service.resolve_report(user_id, data.target_type, data.target_id, data.action)


@router.put("/users/{username}/ban", tags=["관리자"], summary="이용 정지")
def ban(username: str, user_id: UserId) -> s.User:
    return service.set_ban(user_id, username, True)


@router.delete("/users/{username}/ban", tags=["관리자"], summary="이용 정지 풀기")
def unban(username: str, user_id: UserId) -> s.User:
    return service.set_ban(user_id, username, False)
