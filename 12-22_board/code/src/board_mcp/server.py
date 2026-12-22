"""게시판 MCP 서버. Claude 같은 AI가 게시판을 읽고 쓸 수 있게 도구로 내놓는다.

실행: uv run board-mcp   (stdio 방식)

로그인 상태는 서버 프로세스에 저장된다. stdio 방식에서는 Claude Code 세션마다 서버가
따로 뜨므로 세션별 로그인이 된다. 여러 사람이 접속하는 HTTP 방식으로 바꾸려면 연결별 인증이 필요하다.
"""

import functools

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import service

mcp = MCPServer(
    "board",
    instructions=(
        "회원제 일반 게시판입니다. 읽기는 로그인 없이 되고, 글·댓글·추천·신고는 login 후에 됩니다. "
        "글 번호를 모르면 list_posts나 search_posts로 먼저 찾으세요. "
        "삭제·숨김·정지처럼 되돌리기 어려운 일은 실행 전에 사용자에게 확인하세요. "
        "비밀번호는 사용자가 직접 알려줄 때만 쓰고, 답변에 다시 적지 마세요."
    ),
)

# 이 서버 프로세스(= 연결된 Claude 세션 하나)의 로그인 상태
_session: dict = {"user_id": None}


def _uid():
    return _session["user_id"]


def tool(annotations: ToolAnnotations):
    """도구 등록. 입력·권한·횟수 오류(BoardError)는 안내 문구 그대로 AI에게 전달한다."""

    def register(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except service.BoardError as e:
                raise ToolError(str(e)) from e

        return mcp.tool(annotations=annotations)(wrapper)

    return register


READ = ToolAnnotations(readOnlyHint=True)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False)
DELETE = ToolAnnotations(readOnlyHint=False, destructiveHint=True)


# ---------- 계정 ----------

@tool(WRITE)
def register(username: str, password: str) -> dict:
    """회원 가입. 아이디 2~20자(한글·영문·숫자·_), 비밀번호 8자 이상. 첫 가입자는 관리자가 됩니다.
    가입하면 바로 로그인됩니다."""
    user = service.register(username, password)
    _session["user_id"] = user["id"]
    return {"registered": True, "logged_in_as": user}


@tool(WRITE)
def login(username: str, password: str) -> dict:
    """로그인. 5번 틀리면 10분 동안 잠깁니다."""
    user = service.authenticate(username, password)
    _session["user_id"] = user["id"]
    return {"logged_in_as": user}


@tool(WRITE)
def logout() -> dict:
    """로그아웃."""
    _session["user_id"] = None
    return {"logged_in": False}


@tool(READ)
def whoami() -> dict:
    """지금 로그인한 사용자와 권한(member/admin)을 봅니다."""
    return service.whoami(_uid())


# ---------- 읽기 ----------

@tool(READ)
def list_boards() -> list[dict]:
    """게시판 목록, 설명, 글쓰기 권한, 글 수를 봅니다."""
    return service.list_boards(_uid())


@tool(READ)
def list_posts(board: str | None = None, page: int = 1, page_size: int = 10) -> dict:
    """글 목록. 고정글이 맨 위, 나머지는 최신순. 내용은 빠져 있으니 읽으려면 get_post를 쓰세요.

    board: 게시판 이름. 비우면 전체. page: 1부터. page_size: 최대 50.
    """
    return service.list_posts(_uid(), board, page, page_size)


@tool(READ)
def search_posts(keyword: str, board: str | None = None, page: int = 1, page_size: int = 10) -> dict:
    """제목·내용·작성자 아이디에 검색어가 들어간 글을 찾습니다."""
    return service.search_posts(_uid(), keyword, board, page, page_size)


@tool(WRITE)
def get_post(post_id: int) -> dict:
    """글 하나의 내용, 추천 수, 댓글을 읽습니다. 남의 글을 읽으면 조회수가 1 올라갑니다."""
    return service.get_post(_uid(), post_id)


# ---------- 글·댓글 (로그인 필요) ----------

@tool(WRITE)
def create_post(title: str, content: str, board: str = "자유") -> dict:
    """새 글을 씁니다. 제목 100자, 내용 10,000자까지. 10분에 5개까지.
    board: 게시판 이름 (list_boards로 확인). '공지'는 관리자만."""
    return service.create_post(_uid(), title, content, board)


@tool(WRITE)
def update_post(post_id: int, title: str | None = None, content: str | None = None) -> dict:
    """내 글의 제목이나 내용을 고칩니다. 바꿀 것만 넣으면 됩니다."""
    return service.update_post(_uid(), post_id, title, content)


@tool(DELETE)
def delete_post(post_id: int) -> dict:
    """글을 삭제합니다. 작성자 본인이나 관리자만. 관리자는 restore_post로 되살릴 수 있습니다."""
    return service.delete_post(_uid(), post_id)


@tool(WRITE)
def like_post(post_id: int) -> dict:
    """글을 추천합니다. 이미 추천한 글이면 추천이 취소됩니다. 자기 글은 추천할 수 없습니다."""
    return service.like_post(_uid(), post_id)


@tool(WRITE)
def add_comment(post_id: int, content: str) -> dict:
    """글에 댓글을 답니다. 1,000자까지. 10분에 20개까지."""
    return service.add_comment(_uid(), post_id, content)


@tool(DELETE)
def delete_comment(comment_id: int) -> dict:
    """댓글을 삭제합니다. 작성자 본인이나 관리자만. 댓글 번호는 get_post 결과에 있습니다."""
    return service.delete_comment(_uid(), comment_id)


@tool(WRITE)
def report(target_type: str, target_id: int, reason: str) -> dict:
    """글이나 댓글을 신고합니다. target_type: 'post' 또는 'comment'.
    서로 다른 3명이 신고하면 자동으로 숨겨지고 관리자가 검토합니다."""
    return service.report(_uid(), target_type, target_id, reason)


# ---------- 관리자 ----------

@tool(WRITE)
def create_board(name: str, description: str = "", admin_only: bool = False) -> dict:
    """[관리자] 게시판을 만듭니다. admin_only=True면 관리자만 글을 쓸 수 있습니다."""
    return service.create_board(_uid(), name, description, admin_only)


@tool(WRITE)
def pin_post(post_id: int, pinned: bool = True) -> dict:
    """[관리자] 글을 목록 맨 위에 고정하거나(pinned=True) 고정을 풉니다(False)."""
    return service.pin_post(_uid(), post_id, pinned)


@tool(WRITE)
def restore_post(post_id: int) -> dict:
    """[관리자] 삭제된 글을 되살립니다."""
    return service.restore_post(_uid(), post_id)


@tool(READ)
def list_reports(status: str = "open") -> list[dict]:
    """[관리자] 신고 목록을 대상별로 묶어 봅니다. status: open(검토 전), hidden, dismissed."""
    return service.list_reports(_uid(), status)


@tool(DELETE)
def resolve_report(target_type: str, target_id: int, action: str) -> dict:
    """[관리자] 신고를 처리합니다. action='hide'면 숨김, 'dismiss'면 기각하고 다시 보이게 합니다."""
    return service.resolve_report(_uid(), target_type, target_id, action)


@tool(DELETE)
def ban_user(username: str, banned: bool = True) -> dict:
    """[관리자] 사용자를 이용 정지(banned=True)하거나 풉니다(False). 정지되면 글·댓글·추천·신고를 못 합니다."""
    return service.set_ban(_uid(), username, banned)


def main() -> None:
    mcp.run()
