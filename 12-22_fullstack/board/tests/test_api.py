"""백엔드(REST API + HTTP MCP) 시험. 임시 DB로 서버를 실제로 띄운다.

실행: uv run python tests/test_api.py
"""

import asyncio
import logging
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BOARD_DB"] = str(Path(tmp.name) / "api.db")

import httpx2  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402

from board_mcp import service  # noqa: E402
from board_mcp.api import create_app  # noqa: E402

logging.disable(logging.WARNING)  # MCP SDK의 요청 기록이 결과를 가리지 않게 끈다
results = []


def check(name, ok, detail=""):
    ok = bool(ok)
    results.append(ok)
    print(("통과" if ok else "실패"), name, "" if ok else detail)


with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    PORT = sock.getsockname()[1]
BASE = f"http://127.0.0.1:{PORT}"
API = "/api/v1"
server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=PORT, log_level="warning"))
threading.Thread(target=server.run, daemon=True).start()
while not server.started:
    time.sleep(0.05)


def client(token=None):
    return httpx2.Client(base_url=BASE, headers={"Authorization": f"Bearer {token}"} if token else {})


def join(name):
    """가입하고 (응답, 로그인된 클라이언트)를 돌려준다."""
    r = guest.post(f"{API}/auth/register", json={"username": name, "password": "password123"})
    return r, client(r.json().get("token"))


def expect(name, response, status, contains=""):
    check(name, response.status_code == status and contains in response.text, f"{response.status_code} {response.text[:200]}")
    return response


guest = client()

# ---------- 계정 ----------
r, admin = join("관리자")
check("첫 가입자는 관리자", r.status_code == 201 and r.json()["user"]["role"] == "admin", r.text)
check("응답에 비밀번호 정보 없음", "password" not in r.text and "scrypt" not in r.text, r.text)
_, chul = join("철수")
_, young = join("영희")
_, minsu = join("민수")
expect("같은 아이디 가입 거부 409", join("철수")[0], 409, "이미 있는")
expect("짧은 비밀번호 거부 400", guest.post(f"{API}/auth/register", json={"username": "짧은", "password": "1"}), 400, "8자")
expect("입력값 누락 422", guest.post(f"{API}/auth/login", json={"username": "철수"}), 422, "password")
expect("틀린 비밀번호 401", guest.post(f"{API}/auth/login", json={"username": "철수", "password": "wrong-one"}), 401)
check("손님의 me는 null", guest.get(f"{API}/auth/me").json() == {"user": None})
check("가짜 토큰은 손님 취급", client("board_app_fake").get(f"{API}/auth/me").json() == {"user": None})
check("로그인한 me", chul.get(f"{API}/auth/me").json()["user"]["username"] == "철수")

# ---------- 웹 쿠키 로그인과 CSRF ----------
web = httpx2.Client(base_url=BASE)
r = web.post(f"{API}/auth/login", json={"username": "철수", "password": "password123", "session": "cookie"})
cookie = r.headers.get("set-cookie", "")
check("웹 로그인은 HttpOnly 쿠키", "HttpOnly" in cookie and "samesite=lax" in cookie.lower(), cookie)
check("웹 로그인 응답에 토큰 없음", r.json()["token"] is None, r.text)
check("쿠키로 인증됨", web.get(f"{API}/auth/me").json()["user"]["username"] == "철수")
body = {"title": "쿠키 글", "content": "내용"}
expect("전용 헤더 없는 쿠키 요청 거부 (CSRF)", web.post(f"{API}/posts", json=body), 403)
web_post = expect("전용 헤더가 있으면 허용", web.post(f"{API}/posts", json=body, headers={"X-Board-Client": "web"}), 201).json()
old_cookie = web.cookies.get("board_session")
expect("로그아웃", web.post(f"{API}/auth/logout", headers={"X-Board-Client": "web"}), 204)
check("로그아웃하면 토큰도 폐기", client(old_cookie).get(f"{API}/auth/me").json() == {"user": None})

# ---------- 게시판·글 ----------
boards = {b["name"]: b for b in guest.get(f"{API}/boards").json()}
check("기본 게시판 3개", set(boards) == {"공지", "자유", "질문"} and boards["공지"]["admin_only"], str(boards))
r = expect("손님 글쓰기 401", guest.post(f"{API}/posts", json=body), 401, "로그인이 필요")
check("API 오류에 MCP 도구 안내가 섞이지 않음", "도구" not in r.text, r.text)
expect("회원의 공지 글쓰기 403", chul.post(f"{API}/posts", json={**body, "board": "공지"}), 403)
expect("없는 게시판 404", chul.post(f"{API}/posts", json={**body, "board": "없음"}), 404)
expect("빈 제목 400", chul.post(f"{API}/posts", json={"title": " ", "content": "x"}), 400, "제목")
post = expect("글쓰기 201", chul.post(f"{API}/posts", json={"title": "첫 글", "content": "안녕하세요", "board": "질문"}), 201).json()
url = f"{API}/posts/{post['id']}"
check("목록에서 게시판 거르기", [p["id"] for p in guest.get(f"{API}/posts", params={"board": "질문"}).json()["posts"]] == [post["id"]])
check("검색", guest.get(f"{API}/posts", params={"q": "안녕"}).json()["total"] == 1)
check("페이지 나누기", guest.get(f"{API}/posts", params={"page_size": 1}).json()["total_pages"] == 2)
expect("잘못된 페이지 422", guest.get(f"{API}/posts", params={"page": 0}), 422)

guest.get(url)
check("GET은 조회수를 바꾸지 않음", guest.get(url).json()["views"] == 0)
guest.post(f"{url}/views")
chul.post(f"{url}/views")
check("조회수: 남은 +1, 작성자는 그대로", guest.get(url).json()["views"] == 1)

young.put(f"{url}/like")
check("추천은 여러 번 보내도 1", young.put(f"{url}/like").json() == {"id": post["id"], "liked_by_me": True, "likes": 1})
young.delete(f"{url}/like")
check("추천 취소", young.delete(f"{url}/like").json()["likes"] == 0)
expect("자기 글 추천 403", chul.put(f"{url}/like"), 403)

expect("남의 글 수정 403", young.patch(url, json={"title": "해킹"}), 403)
r = chul.patch(url, json={"title": "고친 글"}).json()
check("일부만 수정", r["title"] == "고친 글" and r["content"] == "안녕하세요", str(r))
expect("회원의 고정 403", chul.put(f"{url}/pin"), 403)
check("관리자 고정", admin.put(f"{url}/pin").json()["pinned"] and guest.get(f"{API}/posts").json()["posts"][0]["pinned"])
admin.delete(f"{url}/pin")

c = expect("댓글 201", young.post(f"{url}/comments", json={"content": "반가워요"}), 201).json()
check("글에 댓글 포함", guest.get(url).json()["comments"][0]["content"] == "반가워요")
expect("남의 댓글 삭제 403", chul.delete(f"{API}/comments/{c['id']}"), 403)
expect("자기 댓글 삭제 204", young.delete(f"{API}/comments/{c['id']}"), 204)

expect("남의 글 삭제 403", young.delete(url), 403)
expect("자기 글 삭제 204", chul.delete(url), 204)
expect("지운 글 404", guest.get(url), 404)
expect("회원의 복구 403", chul.post(f"{url}/restore"), 403)
expect("관리자 복구", admin.post(f"{url}/restore"), 200)

# ---------- 신고·관리 ----------
rep = {"target_type": "post", "target_id": post["id"], "reason": "광고"}
young.post(f"{API}/reports", json=rep)
expect("두 번 신고 409", young.post(f"{API}/reports", json=rep), 409)
minsu.post(f"{API}/reports", json=rep)
r = expect("3명 신고", admin.post(f"{API}/reports", json=rep), 201)
check("자동 숨김", r.json()["auto_hidden"] and guest.get(url).status_code == 404, r.text)
expect("회원의 신고 목록 403", chul.get(f"{API}/reports"), 403)
check("관리자 신고 목록", admin.get(f"{API}/reports").json()[0]["reports"] == 3)
admin.post(f"{API}/reports/resolve", json={"target_type": "post", "target_id": post["id"], "action": "dismiss"})
expect("기각하면 다시 보임", guest.get(url), 200)
expect("관리자 게시판 만들기", admin.post(f"{API}/boards", json={"name": "장터", "admin_only": False}), 201)
expect("회원의 게시판 만들기 403", chul.post(f"{API}/boards", json={"name": "몰래"}), 403)
check("이용 정지", admin.put(f"{API}/users/민수/ban").json()["banned"])
expect("정지 회원 글쓰기 403", minsu.post(f"{API}/posts", json=body), 403, "정지")
check("정지 풀기", admin.delete(f"{API}/users/민수/ban").json()["banned"] is False)

codes = [young.post(f"{API}/posts", json={"title": f"도배 {i}", "content": "x"}).status_code for i in range(6)]
check("도배 방지 429", codes == [201] * 5 + [429], str(codes))
for _ in range(5):
    guest.post(f"{API}/auth/login", json={"username": "민수", "password": "wrong-one"})
expect("로그인 잠금 429", guest.post(f"{API}/auth/login", json={"username": "민수", "password": "password123"}), 429)

# ---------- 서버 보호 ----------
expect("낯선 Host 거부", guest.get(f"{API}/posts", headers={"Host": "evil.example"}), 400)
expect("없는 API 404", guest.get(f"{API}/nothing"), 404)
check("폴더 밖 파일 차단", "requires-python" not in guest.get("/..%2f..%2fpyproject.toml").text)
expect("영상 폴더 밖 파일 차단", guest.get("/media/..%2fapi.db"), 404)
check("OpenAPI 문서", len(guest.get("/openapi.json").json()["paths"]) >= 15)

# ---------- MCP 토큰 ----------
expect("손님은 MCP 토큰 못 만듦", guest.post(f"{API}/auth/mcp-tokens", json={"name": "x"}), 401)
made = expect("MCP 토큰 만들기", chul.post(f"{API}/auth/mcp-tokens", json={"name": "내 Claude"}), 201).json()
young_token = young.post(f"{API}/auth/mcp-tokens", json={"name": "영희 Claude"}).json()["token"]
listed = chul.get(f"{API}/auth/mcp-tokens").json()
check("목록에는 토큰 값이 안 보임", len(listed) == 1 and "token" not in listed[0], str(listed))
check("MCP 토큰으로 REST API 못 씀", client(made["token"]).get(f"{API}/auth/me").json() == {"user": None})
with service._conn() as conn:
    stored = str([tuple(r) for r in conn.execute("SELECT * FROM tokens")])
check("DB에 토큰 원문이 없음", made["token"] not in stored)
expect("남의 토큰 삭제 404", young.delete(f"{API}/auth/mcp-tokens/{made['id']}"), 404)


# ---------- HTTP MCP ----------
async def mcp_call(token, tool, **args):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with httpx2.AsyncClient(headers=headers, timeout=20) as http:
        async with streamable_http_client(f"{BASE}/mcp", http_client=http) as streams:
            async with ClientSession(streams[0], streams[1]) as s:
                await s.initialize()
                if tool is None:
                    return {t.name for t in (await s.list_tools()).tools}
                r = await s.call_tool(tool, args)
                return r.content[0].text if r.is_error else (r.structured_content or r.content[0].text)


async def mcp_tests():
    names = await mcp_call(made["token"], None)
    check("HTTP MCP 도구 18개 (계정 도구 제외)", len(names) == 18 and not names & {"login", "register", "logout"}, str(names))
    check("토큰 주인으로 연결", "철수" in str(await mcp_call(made["token"], "whoami")))
    check("토큰 없으면 읽기만", "total" in str(await mcp_call(None, "list_posts")))
    err = str(await mcp_call(None, "create_post", title="t", content="c"))
    check("토큰 없는 글쓰기 거부 + 토큰 안내", "토큰" in err, err)
    r = str(await mcp_call(made["token"], "create_post", title="AI가 쓴 글", content="MCP로 작성"))
    check("MCP로 글쓰기", "AI가 쓴 글" in r, r)
    found = guest.get(f"{API}/posts", params={"q": "AI가 쓴"}).json()["posts"]
    check("MCP로 쓴 글이 REST API에 보임", found and found[0]["author"] == "철수", str(found))
    who = await asyncio.gather(*[mcp_call(t, "whoami") for t in (made["token"], young_token, None) * 5])
    ok = all(("철수", "영희", '"logged_in":false')[i % 3] in str(w) for i, w in enumerate(who))
    check("동시에 접속해도 사용자가 안 섞임", ok, str(who))


asyncio.run(mcp_tests())
app_token = chul.headers["authorization"].split()[1]
init = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
for name, token in (("가짜 토큰", "nope"), ("앱 토큰", app_token)):
    expect(f"{name}으로 MCP 접속 401", client(token).post("/mcp", json=init), 401)
expect("다른 사이트에서 온 MCP 요청 거부", guest.post("/mcp", json=init, headers={
    "Origin": "http://evil.example", "Accept": "application/json, text/event-stream"}), 403)
expect("MCP 연결 해제", chul.delete(f"{API}/auth/mcp-tokens/{made['id']}"), 204)
expect("해제한 토큰은 바로 401", client(made["token"]).post("/mcp", json=init), 401)

server.should_exit = True
print(f"\n{sum(results)}/{len(results)} 통과")
sys.exit(0 if all(results) else 1)
