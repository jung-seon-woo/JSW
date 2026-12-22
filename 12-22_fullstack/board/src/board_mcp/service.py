"""게시판 핵심 로직 (SQLite).

MCP 서버(server.py)는 여기 함수만 부른다. 나중에 웹 화면을 붙여도 같은 함수를 쓰면 된다.
모든 함수는 첫 인자로 지금 로그인한 사용자 번호(user_id, 없으면 None)를 받는다.

플랫폼 기능
- 회원: 가입·로그인 (비밀번호는 scrypt로 해시 저장, 로그인 5번 실패 시 10분 잠금)
- 권한: 첫 가입자는 관리자. 관리자는 게시판 만들기, 고정글, 숨김·복구, 이용 정지
- 게시판: 공지(관리자만 글쓰기)·자유·질문 기본 생성
- 추천, 신고 (서로 다른 3명이 신고하면 자동 숨김, 관리자가 검토)
- 도배 방지: 10분에 글 5개, 댓글 20개, 1시간에 신고 10건
"""

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

# 기본 저장 위치는 사용자 홈 폴더. 플러그인 폴더는 업데이트 때 통째로 바뀌므로 그 안에 두지 않는다.
DEFAULT_DB = Path.home() / ".board-mcp" / "board.db"

MAX_TITLE = 100
MAX_CONTENT = 10_000
MAX_COMMENT = 1_000
MAX_REASON = 200
MAX_BOARD_DESC = 200
MAX_PAGE_SIZE = 50
MIN_PASSWORD = 8
USERNAME_RE = re.compile(r"^[A-Za-z0-9_가-힣]{2,20}$")

# 도배 방지: (최대 횟수, 기간 분)
LIMIT_POST = (5, 10)
LIMIT_COMMENT = (20, 10)
LIMIT_REPORT = (10, 60)
LOGIN_FAIL_LIMIT = (5, 10)
AUTO_HIDE_REPORTS = 3

DEFAULT_BOARDS = [
    ("공지", "운영 공지. 관리자만 글을 쓸 수 있습니다.", "admin"),
    ("자유", "자유롭게 이야기하는 곳", "member"),
    ("질문", "궁금한 것을 묻고 답하는 곳", "member"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'member',   -- member | admin
    banned        INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS login_failures (
    username TEXT NOT NULL,
    at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS boards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT    NOT NULL DEFAULT '',
    write_role  TEXT    NOT NULL DEFAULT 'member',     -- member | admin
    created_at  TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS posts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id   INTEGER NOT NULL REFERENCES boards(id),
    user_id    INTEGER NOT NULL REFERENCES users(id),
    title      TEXT    NOT NULL,
    content    TEXT    NOT NULL,
    views      INTEGER NOT NULL DEFAULT 0,
    pinned     INTEGER NOT NULL DEFAULT 0,
    hidden     INTEGER NOT NULL DEFAULT 0,
    deleted    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id    INTEGER NOT NULL REFERENCES posts(id),
    user_id    INTEGER NOT NULL REFERENCES users(id),
    content    TEXT    NOT NULL,
    hidden     INTEGER NOT NULL DEFAULT 0,
    deleted    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS likes (
    post_id INTEGER NOT NULL REFERENCES posts(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY (post_id, user_id)
);
CREATE TABLE IF NOT EXISTS reports (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT    NOT NULL,                      -- post | comment
    target_id   INTEGER NOT NULL,
    reporter_id INTEGER NOT NULL REFERENCES users(id),
    reason      TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'open',       -- open | hidden | dismissed
    created_at  TEXT    NOT NULL,
    resolved_at TEXT,
    UNIQUE (target_type, target_id, reporter_id)
);
CREATE INDEX IF NOT EXISTS idx_posts_board ON posts(board_id, deleted, pinned, id);
CREATE INDEX IF NOT EXISTS idx_posts_user ON posts(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_comments_post ON comments(post_id, deleted, id);
CREATE INDEX IF NOT EXISTS idx_comments_user ON comments(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_reports_target ON reports(target_type, target_id, status);
"""


class BoardError(ValueError):
    """사용자에게 그대로 보여줄 수 있는 오류 (없는 글, 권한 없음, 입력 오류, 횟수 제한).

    status는 REST API(api/)가 쓰는 HTTP 상태 코드다. MCP와 웹 화면은 문구만 쓴다.
    """

    status = 400


class LoginError(BoardError):
    """로그인하지 않았거나 로그인에 실패함."""

    status = 401


class PermissionDenied(BoardError):
    """누구인지는 알지만 할 수 없는 일."""

    status = 403


class NotFound(BoardError):
    status = 404


class Conflict(BoardError):
    """이미 있거나 이미 한 일."""

    status = 409


class TooMany(BoardError):
    """횟수 제한."""

    status = 429


def db_path() -> Path:
    return Path(os.environ.get("BOARD_DB") or DEFAULT_DB)


@contextmanager
def _conn():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM boards").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO boards (name, description, write_role, created_at) VALUES (?, ?, ?, ?)",
                [(n, d, r, _now()) for n, d, r in DEFAULT_BOARDS],
            )
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now(delta_minutes: int = 0) -> str:
    return (datetime.now() + timedelta(minutes=delta_minutes)).strftime("%Y-%m-%d %H:%M:%S")


def _text(value, name: str, limit: int) -> str:
    value = (value or "").strip()
    if not value:
        raise BoardError(f"{name}을(를) 입력해야 합니다.")
    if len(value) > limit:
        raise BoardError(f"{name}은(는) {limit}자까지 쓸 수 있습니다. (현재 {len(value)}자)")
    return value


# ---------- 사용자·권한 ----------

def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    _, salt_hex, _ = stored.split("$")
    return hmac.compare_digest(_hash_password(password, bytes.fromhex(salt_hex)), stored)


def _actor(conn, user_id: int | None) -> sqlite3.Row | None:
    if user_id is None:
        return None
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def _require_login(actor) -> sqlite3.Row:
    if actor is None:
        raise LoginError("로그인이 필요합니다. login 도구로 먼저 로그인하세요. 계정이 없으면 register로 가입하세요.")
    return actor


def _require_active(actor) -> sqlite3.Row:
    _require_login(actor)
    if actor["banned"]:
        raise PermissionDenied("이용이 정지된 계정입니다. 글·댓글·추천·신고를 할 수 없습니다.")
    return actor


def _require_admin(actor) -> sqlite3.Row:
    _require_login(actor)
    if actor["role"] != "admin":
        raise PermissionDenied("관리자만 할 수 있습니다.")
    return actor


def _is_admin(actor) -> bool:
    return actor is not None and actor["role"] == "admin"


def _rate_limit(conn, sql: str, user_id: int, limit: tuple[int, int], what: str) -> None:
    count, minutes = limit
    since = _now(-minutes)
    rows = conn.execute(sql, (user_id, since)).fetchall()
    if len(rows) >= count:
        oldest = min(r[0] for r in rows)
        wait = datetime.strptime(oldest, "%Y-%m-%d %H:%M:%S") + timedelta(minutes=minutes) - datetime.now()
        wait_min = max(1, -(-int(wait.total_seconds()) // 60))
        raise TooMany(f"{what}은(는) {minutes}분에 {count}번까지입니다. 약 {wait_min}분 뒤에 다시 하세요.")


def _user_public(row) -> dict:
    return {"id": row["id"], "username": row["username"], "role": row["role"], "banned": bool(row["banned"])}


def register(username: str, password: str) -> dict:
    username = (username or "").strip()
    if not USERNAME_RE.match(username):
        raise BoardError("아이디는 2~20자의 한글·영문·숫자·밑줄(_)만 쓸 수 있습니다.")
    if len(password or "") < MIN_PASSWORD:
        raise BoardError(f"비밀번호는 {MIN_PASSWORD}자 이상이어야 합니다.")
    with _conn() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise Conflict("이미 있는 아이디입니다.")
        first = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        role = "admin" if first else "member"
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            (username, _hash_password(password), role, _now()),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _user_public(row)


def authenticate(username: str, password: str) -> dict:
    username = (username or "").strip()
    count, minutes = LOGIN_FAIL_LIMIT
    with _conn() as conn:
        fails = conn.execute(
            "SELECT COUNT(*) FROM login_failures WHERE username = ? AND at >= ?", (username, _now(-minutes))
        ).fetchone()[0]
        if fails >= count:
            raise TooMany(f"로그인에 {count}번 실패해서 잠겼습니다. {minutes}분 뒤에 다시 하세요.")
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        ok = row is not None and _verify_password(password or "", row["password_hash"])
        if ok:
            conn.execute("DELETE FROM login_failures WHERE username = ?", (username,))
        else:
            # 오류를 with 블록 밖에서 내야 실패 기록이 저장된다 (안에서 내면 롤백됨)
            conn.execute("INSERT INTO login_failures (username, at) VALUES (?, ?)", (username, _now()))
    if not ok:
        raise LoginError("아이디 또는 비밀번호가 틀렸습니다.")
    return _user_public(row)


def whoami(user_id: int | None) -> dict:
    with _conn() as conn:
        actor = _actor(conn, user_id)
        if actor is None:
            return {"logged_in": False}
        return {"logged_in": True, **_user_public(actor)}


def set_ban(user_id: int | None, username: str, banned: bool) -> dict:
    with _conn() as conn:
        admin = _require_admin(_actor(conn, user_id))
        row = conn.execute("SELECT * FROM users WHERE username = ?", ((username or "").strip(),)).fetchone()
        if row is None:
            raise NotFound(f"'{username}' 사용자가 없습니다.")
        if row["id"] == admin["id"] or row["role"] == "admin":
            raise PermissionDenied("관리자는 정지할 수 없습니다.")
        conn.execute("UPDATE users SET banned = ? WHERE id = ?", (int(bool(banned)), row["id"]))
        row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
    return _user_public(row)


# ---------- 게시판 ----------

def _board(conn, name: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM boards WHERE name = ?", ((name or "").strip(),)).fetchone()
    if row is None:
        names = ", ".join(r[0] for r in conn.execute("SELECT name FROM boards ORDER BY id"))
        raise NotFound(f"'{name}' 게시판이 없습니다. 있는 게시판: {names}")
    return row


def list_boards(user_id: int | None) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            """SELECT b.*, COUNT(p.id) AS n, MAX(p.created_at) AS last
               FROM boards b LEFT JOIN posts p ON p.board_id = b.id AND p.deleted = 0 AND p.hidden = 0
               GROUP BY b.id ORDER BY b.id"""
        ).fetchall()
    return [
        {
            "board": r["name"],
            "description": r["description"],
            "write": "관리자만" if r["write_role"] == "admin" else "회원 누구나",
            "posts": r["n"],
            "last_post_at": r["last"],
        }
        for r in rows
    ]


def create_board(user_id: int | None, name: str, description: str = "", admin_only: bool = False) -> dict:
    name = _text(name, "게시판 이름", 20)
    description = (description or "").strip()[:MAX_BOARD_DESC]
    with _conn() as conn:
        _require_admin(_actor(conn, user_id))
        if conn.execute("SELECT 1 FROM boards WHERE name = ?", (name,)).fetchone():
            raise Conflict("이미 있는 게시판입니다.")
        conn.execute(
            "INSERT INTO boards (name, description, write_role, created_at) VALUES (?, ?, ?, ?)",
            (name, description, "admin" if admin_only else "member", _now()),
        )
    return {"board": name, "description": description, "write": "관리자만" if admin_only else "회원 누구나"}


# ---------- 글 ----------

def _visible(alias: str, actor) -> tuple[str, tuple]:
    """숨김 글·댓글은 관리자와 작성자 본인에게만 보인다."""
    if _is_admin(actor):
        return "", ()
    if actor is None:
        return f"AND {alias}.hidden = 0", ()
    return f"AND ({alias}.hidden = 0 OR {alias}.user_id = ?)", (actor["id"],)


def _get_post_row(conn, post_id: int, actor, include_deleted: bool = False) -> sqlite3.Row:
    vis, params = _visible("p", actor)
    deleted = "" if include_deleted else "AND p.deleted = 0"
    row = conn.execute(
        f"""SELECT p.*, b.name AS board, u.username AS author
            FROM posts p JOIN boards b ON b.id = p.board_id JOIN users u ON u.id = p.user_id
            WHERE p.id = ? {deleted} {vis}""",
        (post_id, *params),
    ).fetchone()
    if row is None:
        raise NotFound(f"{post_id}번 글이 없습니다. 삭제·숨김됐거나 번호가 틀렸습니다.")
    return row


_LIST_SQL = """
SELECT p.*, b.name AS board, u.username AS author,
       (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id AND c.deleted = 0 AND c.hidden = 0) AS comment_count,
       (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS like_count
FROM posts p JOIN boards b ON b.id = p.board_id JOIN users u ON u.id = p.user_id
WHERE p.deleted = 0 {where}
ORDER BY p.pinned DESC, p.id DESC
LIMIT ? OFFSET ?
"""


def _summary(row) -> dict:
    out = {
        "id": row["id"],
        "board": row["board"],
        "title": row["title"],
        "author": row["author"],
        "views": row["views"],
        "likes": row["like_count"],
        "comments": row["comment_count"],
        "created_at": row["created_at"],
    }
    if row["pinned"]:
        out["pinned"] = True
    if row["hidden"]:
        out["hidden"] = True
    return out


def _page(conn, actor, where: str, params: tuple, page: int, page_size: int) -> dict:
    vis, vparams = _visible("p", actor)
    where = f"{where} {vis}"
    params = (*params, *vparams)
    page = max(1, int(page))
    page_size = max(1, min(int(page_size), MAX_PAGE_SIZE))
    total = conn.execute(
        f"SELECT COUNT(*) FROM posts p JOIN boards b ON b.id = p.board_id JOIN users u ON u.id = p.user_id "
        f"WHERE p.deleted = 0 {where}",
        params,
    ).fetchone()[0]
    rows = conn.execute(_LIST_SQL.format(where=where), (*params, page_size, (page - 1) * page_size)).fetchall()
    return {
        "total": total,
        "page": page,
        "total_pages": max(1, -(-total // page_size)),
        "posts": [_summary(r) for r in rows],
    }


def list_posts(user_id: int | None, board: str | None = None, page: int = 1, page_size: int = 10) -> dict:
    with _conn() as conn:
        actor = _actor(conn, user_id)
        if board and board.strip():
            b = _board(conn, board)
            return _page(conn, actor, "AND p.board_id = ?", (b["id"],), page, page_size)
        return _page(conn, actor, "", (), page, page_size)


def search_posts(user_id: int | None, keyword: str, board: str | None = None, page: int = 1, page_size: int = 10) -> dict:
    keyword = _text(keyword, "검색어", MAX_TITLE)
    like = "%" + keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    where = "AND (p.title LIKE ? ESCAPE '\\' OR p.content LIKE ? ESCAPE '\\' OR u.username LIKE ? ESCAPE '\\')"
    params: tuple = (like, like, like)
    with _conn() as conn:
        actor = _actor(conn, user_id)
        if board and board.strip():
            where += " AND p.board_id = ?"
            params += (_board(conn, board)["id"],)
        return _page(conn, actor, where, params, page, page_size)


def get_post(user_id: int | None, post_id: int, count_view: bool = True) -> dict:
    with _conn() as conn:
        actor = _actor(conn, user_id)
        row = _get_post_row(conn, post_id, actor)
        if count_view and (actor is None or actor["id"] != row["user_id"]):
            conn.execute("UPDATE posts SET views = views + 1 WHERE id = ?", (post_id,))
            row = _get_post_row(conn, post_id, actor)
        vis, vparams = _visible("c", actor)
        comments = conn.execute(
            f"""SELECT c.id, u.username AS author, c.content, c.created_at, c.hidden
                FROM comments c JOIN users u ON u.id = c.user_id
                WHERE c.post_id = ? AND c.deleted = 0 {vis} ORDER BY c.id""",
            (post_id, *vparams),
        ).fetchall()
        likes = conn.execute("SELECT COUNT(*) FROM likes WHERE post_id = ?", (post_id,)).fetchone()[0]
        liked = bool(
            actor
            and conn.execute("SELECT 1 FROM likes WHERE post_id = ? AND user_id = ?", (post_id, actor["id"])).fetchone()
        )
    out = {
        "id": row["id"],
        "board": row["board"],
        "title": row["title"],
        "content": row["content"],
        "author": row["author"],
        "views": row["views"],
        "likes": likes,
        "liked_by_me": liked,
        "pinned": bool(row["pinned"]),
        "hidden": bool(row["hidden"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "comments": [
            {k: c[k] for k in ("id", "author", "content", "created_at")} | ({"hidden": True} if c["hidden"] else {})
            for c in comments
        ],
    }
    return out


def create_post(user_id: int | None, title: str, content: str, board: str = "자유") -> dict:
    title = _text(title, "제목", MAX_TITLE)
    content = _text(content, "내용", MAX_CONTENT)
    with _conn() as conn:
        actor = _require_active(_actor(conn, user_id))
        b = _board(conn, board or "자유")
        if b["write_role"] == "admin" and actor["role"] != "admin":
            raise PermissionDenied(f"'{b['name']}' 게시판은 관리자만 글을 쓸 수 있습니다.")
        if actor["role"] != "admin":
            _rate_limit(conn, "SELECT created_at FROM posts WHERE user_id = ? AND created_at >= ?", actor["id"], LIMIT_POST, "글쓰기")
        cur = conn.execute(
            "INSERT INTO posts (board_id, user_id, title, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (b["id"], actor["id"], title, content, _now()),
        )
        post_id = cur.lastrowid
    return get_post(user_id, post_id, count_view=False)


def update_post(user_id: int | None, post_id: int, title: str | None = None, content: str | None = None) -> dict:
    if title is None and content is None:
        raise BoardError("바꿀 제목이나 내용 중 하나는 있어야 합니다.")
    with _conn() as conn:
        actor = _require_active(_actor(conn, user_id))
        row = _get_post_row(conn, post_id, actor)
        if row["user_id"] != actor["id"]:
            raise PermissionDenied("글 수정은 작성자 본인만 할 수 있습니다.")
        new_title = _text(title, "제목", MAX_TITLE) if title is not None else row["title"]
        new_content = _text(content, "내용", MAX_CONTENT) if content is not None else row["content"]
        conn.execute(
            "UPDATE posts SET title = ?, content = ?, updated_at = ? WHERE id = ?",
            (new_title, new_content, _now(), post_id),
        )
    return get_post(user_id, post_id, count_view=False)


def delete_post(user_id: int | None, post_id: int) -> dict:
    with _conn() as conn:
        actor = _require_login(_actor(conn, user_id))
        row = _get_post_row(conn, post_id, actor)
        if row["user_id"] != actor["id"] and not _is_admin(actor):
            raise PermissionDenied("글 삭제는 작성자 본인이나 관리자만 할 수 있습니다.")
        conn.execute("UPDATE posts SET deleted = 1, updated_at = ? WHERE id = ?", (_now(), post_id))
    return {"deleted": True, "id": post_id, "title": row["title"], "note": "관리자는 restore_post로 되살릴 수 있습니다."}


def restore_post(user_id: int | None, post_id: int) -> dict:
    with _conn() as conn:
        actor = _require_admin(_actor(conn, user_id))
        row = _get_post_row(conn, post_id, actor, include_deleted=True)
        if not row["deleted"]:
            raise BoardError(f"{post_id}번 글은 삭제된 글이 아닙니다.")
        conn.execute("UPDATE posts SET deleted = 0 WHERE id = ?", (post_id,))
    return get_post(user_id, post_id, count_view=False)


def pin_post(user_id: int | None, post_id: int, pinned: bool = True) -> dict:
    with _conn() as conn:
        actor = _require_admin(_actor(conn, user_id))
        _get_post_row(conn, post_id, actor)
        conn.execute("UPDATE posts SET pinned = ? WHERE id = ?", (int(bool(pinned)), post_id))
    return {"id": post_id, "pinned": bool(pinned)}


def set_like(user_id: int | None, post_id: int, liked: bool) -> dict:
    """추천하거나(True) 취소한다(False). 같은 요청을 여러 번 보내도 결과가 같다 (REST API용)."""
    return _like(user_id, post_id, liked)


def like_post(user_id: int | None, post_id: int) -> dict:
    """추천. 한 번 더 누르면 취소된다."""
    return _like(user_id, post_id, None)


def _like(user_id: int | None, post_id: int, liked: bool | None) -> dict:
    with _conn() as conn:
        actor = _require_active(_actor(conn, user_id))
        row = _get_post_row(conn, post_id, actor)
        if row["user_id"] == actor["id"]:
            raise PermissionDenied("자기 글은 추천할 수 없습니다.")
        key = (post_id, actor["id"])
        if liked is None:  # 지금 상태를 뒤집는다
            liked = conn.execute("SELECT 1 FROM likes WHERE post_id = ? AND user_id = ?", key).fetchone() is None
        if liked:
            conn.execute("INSERT OR IGNORE INTO likes (post_id, user_id) VALUES (?, ?)", key)
        else:
            conn.execute("DELETE FROM likes WHERE post_id = ? AND user_id = ?", key)
        count = conn.execute("SELECT COUNT(*) FROM likes WHERE post_id = ?", (post_id,)).fetchone()[0]
    return {"id": post_id, "liked_by_me": liked, "likes": count}


# ---------- 댓글 ----------

def add_comment(user_id: int | None, post_id: int, content: str) -> dict:
    content = _text(content, "댓글", MAX_COMMENT)
    with _conn() as conn:
        actor = _require_active(_actor(conn, user_id))
        _get_post_row(conn, post_id, actor)
        if actor["role"] != "admin":
            _rate_limit(conn, "SELECT created_at FROM comments WHERE user_id = ? AND created_at >= ?", actor["id"], LIMIT_COMMENT, "댓글")
        cur = conn.execute(
            "INSERT INTO comments (post_id, user_id, content, created_at) VALUES (?, ?, ?, ?)",
            (post_id, actor["id"], content, _now()),
        )
    return {"id": cur.lastrowid, "post_id": post_id, "author": actor["username"], "content": content}


def delete_comment(user_id: int | None, comment_id: int) -> dict:
    with _conn() as conn:
        actor = _require_login(_actor(conn, user_id))
        row = conn.execute("SELECT * FROM comments WHERE id = ? AND deleted = 0", (comment_id,)).fetchone()
        if row is None:
            raise NotFound(f"{comment_id}번 댓글이 없습니다.")
        if row["user_id"] != actor["id"] and not _is_admin(actor):
            raise PermissionDenied("댓글 삭제는 작성자 본인이나 관리자만 할 수 있습니다.")
        conn.execute("UPDATE comments SET deleted = 1 WHERE id = ?", (comment_id,))
    return {"deleted": True, "id": comment_id, "post_id": row["post_id"]}


# ---------- 신고·관리 ----------

_TARGET_TABLE = {"post": "posts", "comment": "comments"}


def _target(conn, target_type: str, target_id: int) -> sqlite3.Row:
    table = _TARGET_TABLE.get(target_type)
    if table is None:
        raise BoardError("신고 대상은 'post'(글) 또는 'comment'(댓글)입니다.")
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ? AND deleted = 0", (target_id,)).fetchone()
    if row is None:
        raise NotFound(f"{target_id}번 {'글' if target_type == 'post' else '댓글'}이 없습니다.")
    return row


def report(user_id: int | None, target_type: str, target_id: int, reason: str) -> dict:
    reason = _text(reason, "신고 사유", MAX_REASON)
    with _conn() as conn:
        actor = _require_active(_actor(conn, user_id))
        row = _target(conn, target_type, target_id)
        if row["user_id"] == actor["id"]:
            raise PermissionDenied("자기 글이나 댓글은 신고할 수 없습니다.")
        if conn.execute(
            "SELECT 1 FROM reports WHERE target_type = ? AND target_id = ? AND reporter_id = ?",
            (target_type, target_id, actor["id"]),
        ).fetchone():
            raise Conflict("이미 신고했습니다.")
        _rate_limit(conn, "SELECT created_at FROM reports WHERE reporter_id = ? AND created_at >= ?", actor["id"], LIMIT_REPORT, "신고")
        conn.execute(
            "INSERT INTO reports (target_type, target_id, reporter_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
            (target_type, target_id, actor["id"], reason, _now()),
        )
        n = conn.execute(
            "SELECT COUNT(*) FROM reports WHERE target_type = ? AND target_id = ? AND status = 'open'",
            (target_type, target_id),
        ).fetchone()[0]
        auto_hidden = n >= AUTO_HIDE_REPORTS and not row["hidden"]
        if auto_hidden:
            conn.execute(f"UPDATE {_TARGET_TABLE[target_type]} SET hidden = 1 WHERE id = ?", (target_id,))
    out = {"reported": True, "target_type": target_type, "target_id": target_id, "open_reports": n}
    if auto_hidden:
        out["auto_hidden"] = f"신고 {n}건이 쌓여 자동으로 숨겨졌습니다. 관리자가 검토합니다."
    return out


def list_reports(user_id: int | None, status: str = "open") -> list[dict]:
    if status not in ("open", "hidden", "dismissed"):
        raise BoardError("status는 open(검토 전), hidden(숨김 처리), dismissed(기각) 중 하나입니다.")
    with _conn() as conn:
        _require_admin(_actor(conn, user_id))
        groups = conn.execute(
            """SELECT target_type, target_id, COUNT(*) AS n, GROUP_CONCAT(reason, ' / ') AS reasons, MIN(created_at) AS first
               FROM reports WHERE status = ? GROUP BY target_type, target_id ORDER BY n DESC, first""",
            (status,),
        ).fetchall()
        out = []
        for g in groups:
            table = _TARGET_TABLE[g["target_type"]]
            t = conn.execute(
                f"SELECT t.*, u.username FROM {table} t JOIN users u ON u.id = t.user_id WHERE t.id = ?", (g["target_id"],)
            ).fetchone()
            preview = (t["title"] if g["target_type"] == "post" else t["content"]) if t else "(없음)"
            out.append(
                {
                    "target_type": g["target_type"],
                    "target_id": g["target_id"],
                    "reports": g["n"],
                    "reasons": g["reasons"],
                    "author": t["username"] if t else None,
                    "preview": preview[:80],
                    "hidden": bool(t["hidden"]) if t else None,
                    "deleted": bool(t["deleted"]) if t else None,
                }
            )
    return out


def resolve_report(user_id: int | None, target_type: str, target_id: int, action: str) -> dict:
    """관리자 검토: action='hide'면 숨김 유지·처리, 'dismiss'면 신고 기각하고 다시 보이게."""
    if action not in ("hide", "dismiss"):
        raise BoardError("action은 hide(숨김) 또는 dismiss(기각) 중 하나입니다.")
    with _conn() as conn:
        _require_admin(_actor(conn, user_id))
        _target(conn, target_type, target_id)
        hidden = 1 if action == "hide" else 0
        conn.execute(f"UPDATE {_TARGET_TABLE[target_type]} SET hidden = ? WHERE id = ?", (hidden, target_id))
        cur = conn.execute(
            "UPDATE reports SET status = ?, resolved_at = ? WHERE target_type = ? AND target_id = ? AND status = 'open'",
            ("hidden" if hidden else "dismissed", _now(), target_type, target_id),
        )
    return {"target_type": target_type, "target_id": target_id, "hidden": bool(hidden), "resolved_reports": cur.rowcount}
