"""웹 화면 시험 (Flask 테스트 클라이언트). 임시 DB를 쓴다.

실행: uv run python tests/test_web.py
"""

import os
import re
import sys
import tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ["BOARD_DB"] = str(Path(tmp.name) / "web.db")

from board_mcp import service  # noqa: E402
from board_mcp.web import create_app  # noqa: E402

results = []


def check(name, ok, detail=""):
    ok = bool(ok)
    results.append(ok)
    print(("통과" if ok else "실패"), name, "" if ok else detail)


def csrf(client, path="/"):
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    return m.group(1) if m else ""


def post(client, path, data, page="/"):
    return client.post(path, data={**data, "csrf": csrf(client, page)}, follow_redirects=True)


app = create_app()
app.testing = True
admin, chul, young = app.test_client(), app.test_client(), app.test_client()

html = admin.get("/").get_data(as_text=True)
check("첫 화면: 게시판 탭", all(b in html for b in ("공지", "자유", "질문")) and "아직 글이 없습니다" in html)

r = admin.post("/register", data={"username": "운영자", "password": "password123", "password2": "password123"})
check("CSRF 토큰 없는 요청 거부", r.status_code == 400)

r = post(admin, "/register", {"username": "운영자", "password": "password123", "password2": "password123"}, "/register")
check("가입 + 첫 가입자 관리자", "관리자가 되었습니다" in r.get_data(as_text=True))
post(chul, "/register", {"username": "철수", "password": "password123", "password2": "password123"}, "/register")
post(young, "/register", {"username": "영희", "password": "password123", "password2": "password123"}, "/register")

r = post(chul, "/write", {"board": "공지", "title": "몰래 공지", "content": "x"}, "/write")
check("일반 회원 공지 쓰기 거부", "관리자만" in r.get_data(as_text=True))
r = post(chul, "/write", {"board": "자유", "title": "<script>alert(1)</script>첫 글", "content": "안녕하세요\n두 줄"}, "/write")
body = r.get_data(as_text=True)
check("글쓰기 → 글 화면", "안녕하세요" in body and "<script>alert(1)</script>" not in body and "&lt;script&gt;" in body)
pid = int(re.search(r"/post/(\d+)/like", body).group(1))

r = post(young, f"/post/{pid}/comment", {"content": "반가워요"}, f"/post/{pid}")
check("댓글", "반가워요" in r.get_data(as_text=True))
r = post(young, f"/post/{pid}/like", {}, f"/post/{pid}")
check("추천", "추천 1" in r.get_data(as_text=True))

young.get(f"/post/{pid}")
young.get(f"/post/{pid}")
check("같은 사람이 여러 번 봐도 조회수 1번만", service.get_post(None, pid, count_view=False)["views"] == 1)

r = post(young, f"/post/{pid}/edit", {"title": "해킹", "content": "x"}, f"/post/{pid}")
check("남의 글 수정 거부", "본인만" in r.get_data(as_text=True))
r = post(chul, f"/post/{pid}/edit", {"title": "첫 글(수정)", "content": "고침"}, f"/post/{pid}/edit")
check("내 글 수정", "첫 글(수정)" in r.get_data(as_text=True))

r = post(young, "/report", {"target_type": "post", "target_id": pid, "reason": "광고"}, f"/post/{pid}")
check("신고", "신고했습니다" in r.get_data(as_text=True))

check("일반 회원 관리 화면 막힘", chul.get("/admin").status_code == 404)
html = admin.get("/admin").get_data(as_text=True)
check("관리 화면: 신고 목록", "신고 1건" in html and "광고" in html)
r = post(admin, "/admin/resolve", {"target_type": "post", "target_id": pid, "action": "hide"}, "/admin")
check("신고 처리: 숨기기", "처리했습니다" in r.get_data(as_text=True))
check("숨긴 글은 로그아웃 상태에서 안 보임", app.test_client().get(f"/post/{pid}").status_code == 404)

r = post(admin, "/write", {"board": "공지", "title": "이용 규칙", "content": "존중합시다"}, "/write")
nid = int(re.search(r"/post/(\d+)/like", r.get_data(as_text=True)).group(1))
post(admin, f"/post/{nid}/pin", {"pinned": "1"}, f"/post/{nid}")
html = app.test_client().get("/").get_data(as_text=True)
check("고정글 맨 위", html.find("이용 규칙") < html.find("첫 글") or "첫 글" not in html)

r = post(admin, "/admin/ban", {"username": "영희", "banned": "1"}, "/admin")
check("이용 정지", "이용 정지" in r.get_data(as_text=True))
r = post(young, f"/post/{nid}/comment", {"content": "정지 중"}, f"/post/{nid}")
check("정지 회원 댓글 거부", "정지된 계정" in r.get_data(as_text=True))

html = app.test_client().get("/?q=규칙").get_data(as_text=True)
check("검색", "이용 규칙" in html and "검색 결과 1건" in html)
r = app.test_client().get("/login?next=//evil.example")
check("로그인 화면", r.status_code == 200)
c = app.test_client()
r = c.post("/login", data={"username": "철수", "password": "password123", "next": "//evil.example", "csrf": csrf(c, "/login")})
check("외부 주소로 돌려보내지 않음", r.headers["Location"] in ("/", "http://localhost/"), r.headers.get("Location"))

print(f"\n{sum(results)}/{len(results)} 통과")
tmp.cleanup()
sys.exit(0 if all(results) else 1)
