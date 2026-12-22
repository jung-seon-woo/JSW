"""MCP 서버를 실제로 띄워서(stdio) 도구를 불러 보는 시험.

실행: uv run python tests/test_mcp.py
임시 DB를 쓰므로 실제 board.db는 건드리지 않는다.
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parents[1]
results = []


def check(name, ok, detail=""):
    ok = bool(ok)
    results.append(ok)
    print(("통과" if ok else "실패"), name, detail if not ok else "")


async def call(session, tool, **args):
    r = await session.call_tool(tool, args)
    text = r.content[0].text if r.content else ""
    if r.is_error:
        return None, text
    data = r.structured_content
    if isinstance(data, dict) and set(data) == {"result"}:
        data = data["result"]
    if data is None:
        data = json.loads(text)
    return data, text


async def as_user(s, name):
    await call(s, "logout")
    d, err = await call(s, "login", username=name, password="password123")
    assert d, err


async def run(db):
    env = {**os.environ, "BOARD_DB": db, "PYTHONIOENCODING": "utf-8"}
    params = StdioServerParameters(command="uv", args=["run", "--directory", str(ROOT), "board-mcp"], env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as s:
            await s.initialize()
            tools = {t.name for t in (await s.list_tools()).tools}
            check("도구 21개 등록", len(tools) == 21, str(sorted(tools)))

            # --- 계정 ---
            _, err = await call(s, "create_post", title="t", content="c")
            check("로그인 없이 글쓰기 거부", "로그인" in err, err)
            a, _ = await call(s, "register", username="관리자", password="password123")
            check("첫 가입자는 관리자", a and a["logged_in_as"]["role"] == "admin", str(a))
            for name in ("철수", "영희", "민수", "지수"):
                u, err = await call(s, "register", username=name, password="password123")
                assert u, err
            check("두 번째부터 일반 회원", u["logged_in_as"]["role"] == "member")
            _, err = await call(s, "register", username="철수", password="password123")
            check("중복 아이디 거부", "이미" in err, err)
            _, err = await call(s, "register", username="새사람", password="123")
            check("짧은 비밀번호 거부", "8자" in err, err)

            await call(s, "logout")
            for _ in range(5):
                await call(s, "login", username="지수", password="wrong-pass")
            _, err = await call(s, "login", username="지수", password="password123")
            check("로그인 5번 실패 시 잠금", "잠겼" in err, err)
            w, _ = await call(s, "whoami")
            check("잠금 중엔 로그인 안 됨", w == {"logged_in": False}, str(w))

            # --- 게시판·글 ---
            b, _ = await call(s, "list_boards")
            check("기본 게시판 3개", [x["board"] for x in b] == ["공지", "자유", "질문"], str(b))

            await as_user(s, "철수")
            _, err = await call(s, "create_post", title="공지", content="c", board="공지")
            check("일반 회원은 공지 게시판 글쓰기 거부", "관리자만" in err, err)
            _, err = await call(s, "create_post", title="t", content="c", board="없는곳")
            check("없는 게시판 거부", "없습니다" in err, err)
            p1, _ = await call(s, "create_post", title="첫 글", content="안녕하세요", board="자유")
            check("글 쓰기", p1 and p1["author"] == "철수" and p1["board"] == "자유")
            for i in range(4):
                await call(s, "create_post", title=f"글{i}", content="내용")
            _, err = await call(s, "create_post", title="여섯 번째", content="내용")
            check("도배 방지 (10분에 5개)", "5번까지" in err, err)

            await as_user(s, "관리자")
            n, _ = await call(s, "create_post", title="이용 규칙", content="서로 존중합시다", board="공지")
            check("관리자는 공지 작성", n and n["board"] == "공지")
            await call(s, "pin_post", post_id=n["id"])
            lst, _ = await call(s, "list_posts")
            check("고정글이 맨 위", lst["posts"][0]["id"] == n["id"] and lst["posts"][0].get("pinned"))
            nb, _ = await call(s, "create_board", name="장터", description="사고팔기")
            check("관리자 게시판 만들기", nb and nb["board"] == "장터")

            await as_user(s, "영희")
            _, err = await call(s, "create_board", name="몰래")
            check("일반 회원 게시판 만들기 거부", "관리자만" in err, err)
            _, err = await call(s, "update_post", post_id=p1["id"], title="해킹")
            check("남의 글 수정 거부", "본인" in err, err)
            _, err = await call(s, "delete_post", post_id=p1["id"])
            check("남의 글 삭제 거부", "본인" in err, err)

            # --- 추천·댓글 ---
            lk, _ = await call(s, "like_post", post_id=p1["id"])
            check("추천", lk and lk["likes"] == 1 and lk["liked_by_me"])
            lk, _ = await call(s, "like_post", post_id=p1["id"])
            check("다시 누르면 추천 취소", lk and lk["likes"] == 0)
            await call(s, "like_post", post_id=p1["id"])
            c, _ = await call(s, "add_comment", post_id=p1["id"], content="반가워요")
            check("댓글", c and c["author"] == "영희")
            g, _ = await call(s, "get_post", post_id=p1["id"])
            check("글 읽기: 조회수·추천·댓글", g["views"] == 1 and g["likes"] == 1 and len(g["comments"]) == 1, str(g))

            await as_user(s, "철수")
            _, err = await call(s, "like_post", post_id=p1["id"])
            check("자기 글 추천 거부", "자기" in err, err)
            g, _ = await call(s, "get_post", post_id=p1["id"])
            check("자기 글 읽으면 조회수 그대로", g["views"] == 1)
            _, err = await call(s, "delete_comment", comment_id=c["id"])
            check("남의 댓글 삭제 거부", "본인" in err, err)

            # --- 신고 → 자동 숨김 → 관리자 검토 ---
            await as_user(s, "영희")
            bad, _ = await call(s, "create_post", title="광고입니다", content="싸게 팝니다")
            for name in ("철수", "민수"):
                await as_user(s, name)
                r, _ = await call(s, "report", target_type="post", target_id=bad["id"], reason="광고")
            _, err = await call(s, "report", target_type="post", target_id=bad["id"], reason="또")
            check("중복 신고 거부", "이미" in err, err)
            check("신고 2건까지는 보임", r and "auto_hidden" not in r)
            await as_user(s, "관리자")
            r, _ = await call(s, "report", target_type="post", target_id=bad["id"], reason="광고 맞음")
            check("신고 3건이면 자동 숨김", r and "auto_hidden" in r, str(r))

            await as_user(s, "민수")
            _, err = await call(s, "get_post", post_id=bad["id"])
            check("숨긴 글은 다른 회원에게 안 보임", "없습니다" in err, err)
            await as_user(s, "영희")
            g, _ = await call(s, "get_post", post_id=bad["id"])
            check("숨긴 글도 작성자에게는 보임 (숨김 표시)", g and g["hidden"])

            await as_user(s, "관리자")
            rep, _ = await call(s, "list_reports")
            check("관리자 신고 목록", rep and rep[0]["target_id"] == bad["id"] and rep[0]["reports"] == 3, str(rep))
            res, _ = await call(s, "resolve_report", target_type="post", target_id=bad["id"], action="dismiss")
            check("신고 기각하면 다시 보임", res and not res["hidden"] and res["resolved_reports"] == 3)
            await as_user(s, "민수")
            g, _ = await call(s, "get_post", post_id=bad["id"])
            check("기각 후 다른 회원도 봄", g is not None)

            # --- 관리자 삭제·복구, 이용 정지 ---
            await as_user(s, "관리자")
            d, _ = await call(s, "delete_post", post_id=bad["id"])
            check("관리자는 남의 글 삭제", d and d["deleted"])
            rs, _ = await call(s, "restore_post", post_id=bad["id"])
            check("관리자 글 복구", rs and rs["id"] == bad["id"])
            bn, _ = await call(s, "ban_user", username="민수")
            check("이용 정지", bn and bn["banned"])
            _, err = await call(s, "ban_user", username="관리자")
            check("관리자는 정지 불가", "관리자는" in err, err)
            await as_user(s, "민수")
            _, err = await call(s, "add_comment", post_id=p1["id"], content="정지 중")
            check("정지된 회원 댓글 거부", "정지" in err, err)
            lst, _ = await call(s, "list_posts", board="자유", page_size=3)
            check("정지돼도 읽기는 됨 + 페이지 나누기", lst["total"] == 6 and len(lst["posts"]) == 3 and lst["total_pages"] == 2, str(lst))

            f, _ = await call(s, "search_posts", keyword="%")
            check("검색어 특수문자(%)는 글자로 취급", f["total"] == 0)
            f, _ = await call(s, "search_posts", keyword="영희")
            check("작성자 아이디로 검색", f["total"] == 1)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(str(Path(tmp) / "test.db")))
    print(f"\n{sum(results)}/{len(results)} 통과")
    sys.exit(0 if all(results) else 1)
