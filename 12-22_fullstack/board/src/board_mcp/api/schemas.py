"""요청·응답의 모양 (Pydantic). /docs 문서도 여기서 자동으로 만들어진다.

글자 수나 아이디 규칙은 여기서 검사하지 않는다. service.py가 검사하고 한국어 안내를 돌려준다.
규칙을 한 곳에만 두어야 웹·앱·MCP가 똑같이 동작한다.
"""

from typing import Literal

from pydantic import BaseModel

TargetType = Literal["post", "comment"]


class Credentials(BaseModel):
    username: str
    password: str
    # cookie: 웹 브라우저용. 토큰을 HttpOnly 쿠키에 넣어 자바스크립트가 읽지 못하게 한다
    # token:  앱용. 토큰을 응답으로 주면 앱이 보안 저장소에 보관한다
    session: Literal["cookie", "token"] = "token"


class User(BaseModel):
    id: int
    username: str
    role: Literal["member", "admin"]
    banned: bool


class Session(BaseModel):
    user: User
    token: str | None = None


class Me(BaseModel):
    user: User | None


class TokenCreate(BaseModel):
    name: str


class TokenInfo(BaseModel):
    id: int
    name: str
    created_at: str
    expires_at: str


class TokenCreated(TokenInfo):
    token: str


class Board(BaseModel):
    name: str
    description: str
    admin_only: bool
    posts: int = 0
    last_post_at: str | None = None


class BoardCreate(BaseModel):
    name: str
    description: str = ""
    admin_only: bool = False


class PostSummary(BaseModel):
    id: int
    board: str
    title: str
    author: str
    views: int
    likes: int
    comments: int
    pinned: bool = False
    hidden: bool = False
    created_at: str


class PostPage(BaseModel):
    total: int
    page: int
    total_pages: int
    posts: list[PostSummary]


class Comment(BaseModel):
    id: int
    author: str
    content: str
    created_at: str
    hidden: bool = False


class Post(BaseModel):
    id: int
    board: str
    title: str
    content: str
    author: str
    views: int
    likes: int
    liked_by_me: bool
    pinned: bool
    hidden: bool
    created_at: str
    updated_at: str | None
    comments: list[Comment]
    videos: list[str] = []


class PostCreate(BaseModel):
    title: str
    content: str
    board: str = "자유"


class PostUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


class LikeState(BaseModel):
    id: int
    liked_by_me: bool
    likes: int


class PinState(BaseModel):
    id: int
    pinned: bool


class CommentCreate(BaseModel):
    content: str


class CommentCreated(BaseModel):
    id: int
    post_id: int
    author: str
    content: str


class ReportCreate(BaseModel):
    target_type: TargetType
    target_id: int
    reason: str


class ReportCreated(BaseModel):
    target_type: TargetType
    target_id: int
    auto_hidden: bool


class ReportGroup(BaseModel):
    target_type: TargetType
    target_id: int
    reports: int
    reasons: str
    author: str | None
    preview: str
    hidden: bool | None
    deleted: bool | None


class ReportResolve(BaseModel):
    target_type: TargetType
    target_id: int
    action: Literal["hide", "dismiss"]


class ReportResolved(BaseModel):
    target_type: TargetType
    target_id: int
    hidden: bool
    resolved_reports: int
