"""로그인 토큰. 웹·앱 로그인과 MCP 연결에 쓴다.

토큰 = 로그인에 성공하면 받는 무작위 문자열. 다음 요청부터 비밀번호 대신 보여준다.
DB에는 토큰의 해시만 저장한다. DB가 유출돼도 토큰을 되살릴 수 없고,
행을 지우면 바로 못 쓰게 된다 (로그아웃·연결 해제).

kind로 쓸 수 있는 곳을 나눈다.
- web, app: REST API 전용
- mcp: /mcp 전용. AI에게 준 토큰으로 새 토큰을 만들거나 REST API를 부를 수 없다
"""

import hashlib
import secrets

from .. import service

DAYS = {"web": 30, "app": 30, "mcp": 90}
MAX_NAME = 40
MAX_MCP_TOKENS = 10

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tokens (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    kind       TEXT    NOT NULL,                        -- web | app | mcp
    name       TEXT    NOT NULL,
    token_hash TEXT    NOT NULL UNIQUE,
    created_at TEXT    NOT NULL,
    expires_at TEXT    NOT NULL
)
"""


def init() -> None:
    """서버를 켤 때 한 번: 표를 만들고 만료된 토큰을 치운다."""
    with service._conn() as conn:
        conn.execute(_SCHEMA)
        conn.execute("DELETE FROM tokens WHERE expires_at <= ?", (service._now(),))


def _hash(token: str) -> str:
    # 토큰은 추측할 수 없는 긴 난수라서 비밀번호와 달리 빠른 해시로 충분하다
    return hashlib.sha256(token.encode()).hexdigest()


def create(user_id: int, kind: str, name: str = "") -> dict:
    name = service._text(name, "이름", MAX_NAME) if kind == "mcp" else kind
    token = f"board_{kind}_{secrets.token_urlsafe(32)}"
    with service._conn() as conn:
        if kind == "mcp":
            count = conn.execute(
                "SELECT COUNT(*) FROM tokens WHERE user_id = ? AND kind = 'mcp' AND expires_at > ?",
                (user_id, service._now()),
            ).fetchone()[0]
            if count >= MAX_MCP_TOKENS:
                raise service.Conflict(f"MCP 토큰은 {MAX_MCP_TOKENS}개까지입니다. 안 쓰는 것을 먼저 지우세요.")
        now, expires = service._now(), service._now(DAYS[kind] * 24 * 60)
        cur = conn.execute(
            "INSERT INTO tokens (user_id, kind, name, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, kind, name, _hash(token), now, expires),
        )
    return {"id": cur.lastrowid, "name": name, "created_at": now, "expires_at": expires, "token": token}


def find_user(token: str, kinds: tuple[str, ...]) -> int | None:
    """토큰 주인의 사용자 번호. 없거나 만료됐거나 다른 용도의 토큰이면 None."""
    with service._conn() as conn:
        row = conn.execute(
            "SELECT user_id, kind FROM tokens WHERE token_hash = ? AND expires_at > ?", (_hash(token), service._now())
        ).fetchone()
    return row["user_id"] if row and row["kind"] in kinds else None


def revoke(token: str) -> None:
    with service._conn() as conn:
        conn.execute("DELETE FROM tokens WHERE token_hash = ?", (_hash(token),))


def list_mcp(user_id: int) -> list[dict]:
    with service._conn() as conn:
        rows = conn.execute(
            "SELECT id, name, created_at, expires_at FROM tokens "
            "WHERE user_id = ? AND kind = 'mcp' AND expires_at > ? ORDER BY id DESC",
            (user_id, service._now()),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_mcp(user_id: int, token_id: int) -> None:
    with service._conn() as conn:
        cur = conn.execute("DELETE FROM tokens WHERE id = ? AND user_id = ? AND kind = 'mcp'", (token_id, user_id))
        if cur.rowcount == 0:
            raise service.NotFound(f"{token_id}번 토큰이 없습니다.")
