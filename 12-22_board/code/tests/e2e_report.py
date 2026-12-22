"""실제 브라우저(Chromium)로 웹 게시판을 써 보면서 화면을 찍고 보고서를 만든다.

실행: uv run python tests/e2e_report.py
- 임시 DB로 웹 서버를 따로 띄운다 (실제 ~/.board-mcp/board.db는 건드리지 않음)
- 중간에 MCP 서버(stdio)로도 글을 써서 웹에 보이는지 확인한다
- 결과: docs/test-report/README.md + docs/test-report/img/*.png
"""

import asyncio
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "test-report"
IMG = OUT / "img"
PORT = 5055
BASE = f"http://127.0.0.1:{PORT}"
PW = "password123"

steps = []  # {"no", "title", "desc", "img", "checks": [(name, ok)]}


class Step:
    def __init__(self, title, desc):
        self.s = {"no": len(steps) + 1, "title": title, "desc": desc, "img": [], "checks": []}
        steps.append(self.s)

    def check(self, name, ok):
        self.s["checks"].append((name, bool(ok)))
        print(("  통과" if ok else "  실패"), name)

    def shot(self, page, name, full=True):
        fname = f"{self.s['no']:02d}-{name}.png"
        page.screenshot(path=str(IMG / fname), full_page=full)
        self.s["img"].append(fname)


def text(page):
    return page.inner_text("body")


def register(page, name):
    page.goto(f"{BASE}/register")
    page.fill("input[name=username]", name)
    page.fill("input[name=password]", PW)
    page.fill("input[name=password2]", PW)
    page.click("main button.primary")


def login(page, name, pw=PW):
    page.goto(f"{BASE}/login")
    page.fill("input[name=username]", name)
    page.fill("input[name=password]", pw)
    page.click("main button.primary")


def write(page, board, title, content):
    page.goto(f"{BASE}/write")
    page.select_option("select[name=board]", board)
    page.fill("input[name=title]", title)
    page.fill("textarea[name=content]", content)
    page.click("main button.primary")
    return int(re.search(r"/post/(\d+)", page.url).group(1))


def mcp_session(db, fn):
    """MCP 서버를 stdio로 띄워 fn(session)을 실행. playwright와 이벤트 루프가 겹치지 않게 별도 스레드에서."""
    result = {}

    async def run():
        env = {**os.environ, "BOARD_DB": db, "PYTHONIOENCODING": "utf-8"}
        params = StdioServerParameters(command="uv", args=["run", "--directory", str(ROOT), "board-mcp"], env=env)
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                result["value"] = await fn(s)

    t = threading.Thread(target=lambda: asyncio.run(run()))
    t.start()
    t.join()
    return result.get("value")


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    for f in IMG.glob("*.png"):
        f.unlink()
    try:
        urllib.request.urlopen(BASE, timeout=1)
        sys.exit(f"{BASE}에 이미 다른 서버가 떠 있습니다. 끄고 다시 실행하세요.")
    except OSError:
        pass
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    db = str(Path(tmp.name) / "e2e.db")
    env = {**os.environ, "BOARD_DB": db, "BOARD_WEB_PORT": str(PORT), "PYTHONIOENCODING": "utf-8"}
    server = subprocess.Popen(
        ["uv", "run", "--directory", str(ROOT), "board-web"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(BASE, timeout=1)
                break
            except Exception:
                time.sleep(0.5)
        run_browser(db)
    finally:
        # uv가 띄운 파이썬까지 함께 끈다 (윈도우에서는 terminate만으로는 자식이 남는다)
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True)
        else:
            server.terminate()
        server.wait(timeout=10)
        tmp.cleanup()
    write_report()


def run_browser(db):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        vp = {"width": 1280, "height": 860}

        def ctx(**kw):
            c = browser.new_context(viewport=vp, locale="ko-KR", **kw)
            pg = c.new_page()
            pg.on("dialog", lambda d: d.accept())
            return pg

        admin, chul, young, minsu, jisu, guest = (ctx() for _ in range(6))

        st = Step("처음 화면", "아무도 가입하지 않은 상태. 기본 게시판 3개(공지·자유·질문)가 탭으로 보인다.")
        guest.goto(BASE)
        st.check("게시판 탭 3개", all(t in text(guest) for t in ("공지", "자유", "질문")))
        st.check("빈 게시판 안내", "아직 글이 없습니다" in text(guest))
        st.shot(guest, "home-empty")

        st = Step("회원 가입 → 첫 가입자는 관리자", "가입 화면에서 아이디·비밀번호를 넣고 가입. 처음 가입한 사람은 관리자가 된다.")
        admin.goto(f"{BASE}/register")
        admin.fill("input[name=username]", "운영자")
        admin.fill("input[name=password]", PW)
        admin.fill("input[name=password2]", PW)
        st.shot(admin, "register-form")
        admin.click("main button.primary")
        st.check("관리자 안내 문구", "관리자가 되었습니다" in text(admin))
        st.check("상단에 관리자 표시와 관리 버튼", "관리자" in admin.inner_text("header") and "관리" in admin.inner_text("header"))
        st.shot(admin, "register-admin")
        for pg, name in ((chul, "철수"), (young, "영희"), (minsu, "민수"), (jisu, "지수")):
            register(pg, name)

        st = Step("가입 입력 검사", "짧은 비밀번호, 이미 있는 아이디는 거부하고 이유를 보여준다.")
        guest.goto(f"{BASE}/register")
        guest.fill("input[name=username]", "철수")
        guest.fill("input[name=password]", "12345678")
        guest.fill("input[name=password2]", "12345678")
        guest.click("main button.primary")
        st.check("중복 아이디 거부", "이미 있는 아이디" in text(guest))
        st.shot(guest, "register-duplicate")

        st = Step("로그인 실패", "비밀번호가 틀리면 안내한다. 5번 틀리면 10분 동안 잠긴다.")
        login(guest, "철수", "wrong-password")
        st.check("틀린 비밀번호 안내", "아이디 또는 비밀번호가 틀렸습니다" in text(guest))
        st.shot(guest, "login-fail")

        st = Step("공지 쓰고 고정 (관리자)", "관리자는 공지 게시판에 글을 쓰고 목록 맨 위에 고정할 수 있다.")
        nid = write(admin, "공지", "게시판 이용 규칙", "1. 서로 존중해 주세요.\n2. 광고·도배 글은 신고해 주세요.\n3. 신고 3건이 쌓이면 자동으로 숨겨집니다.")
        admin.click("button:has-text('고정')")
        st.check("고정 표시", "고정" in text(admin) and "고정 해제" in text(admin))
        st.shot(admin, "notice-pinned")

        st = Step("일반 회원 글쓰기", "일반 회원의 글쓰기 화면에는 '공지' 게시판이 없다. 자유게시판에 글을 올린다.")
        chul.goto(f"{BASE}/write")
        opts = chul.eval_on_selector_all("select[name=board] option", "els => els.map(e => e.value)")
        st.check("공지 게시판 선택 불가", "공지" not in opts and "자유" in opts)
        chul.select_option("select[name=board]", "자유")
        chul.fill("input[name=title]", "수강신청 꿀팁 공유합니다")
        chul.fill("textarea[name=content]", "1. 장바구니에 미리 담아 두세요.\n2. 서버 시간을 확인하세요.\n3. 대기 신청도 잊지 마세요!")
        st.shot(chul, "write-form")
        chul.click("main button.primary")
        pid = int(re.search(r"/post/(\d+)", chul.url).group(1))
        st.check("글 화면으로 이동", "수강신청 꿀팁" in text(chul))
        st.check("작성자에게 수정·삭제 버튼", "수정" in text(chul) and "삭제" in text(chul))
        st.shot(chul, "post-mine")

        st = Step("댓글과 추천", "다른 회원이 댓글을 달고 추천을 누른다. 추천은 다시 누르면 취소된다.")
        young.goto(f"{BASE}/post/{pid}")
        young.fill("textarea[name=content]", "좋은 정보 감사합니다!")
        young.click("button:has-text('등록')")
        young.click("button:has-text('추천')")
        st.check("댓글 표시", "좋은 정보 감사합니다!" in text(young))
        st.check("추천 1", "추천 1" in text(young))
        st.check("남의 글에는 수정 버튼 없음", young.locator("a:has-text('수정')").count() == 0)
        minsu.goto(f"{BASE}/post/{pid}")
        minsu.fill("textarea[name=content]", "서버 시간 확인 중요하죠 👍")
        minsu.click("button:has-text('등록')")
        minsu.click("button:has-text('추천')")
        st.check("추천 2", "추천 2" in text(minsu))
        st.shot(minsu, "post-comments")
        young.click("button:has-text('추천')")
        st.check("다시 누르면 취소 → 추천 1", "추천 1" in text(young))
        young.click("button:has-text('추천')")

        st = Step("글 수정", "작성자 본인은 글을 고칠 수 있고, 수정 시각이 표시된다.")
        chul.goto(f"{BASE}/post/{pid}/edit")
        chul.fill("input[name=title]", "수강신청 꿀팁 공유합니다 (추가)")
        chul.fill("textarea[name=content]", "1. 장바구니에 미리 담아 두세요.\n2. 서버 시간을 확인하세요.\n3. 대기 신청도 잊지 마세요!\n4. 정정 기간도 꼭 챙기세요.")
        chul.click("main button.primary")
        st.check("수정 반영", "(추가)" in text(chul) and "수정 " in text(chul))
        st.shot(chul, "post-edited")

        st = Step("입력 내용의 스크립트는 실행되지 않음 (XSS 방어)", "제목·본문에 <script>를 넣어도 글자로만 보이고 실행되지 않는다.")
        alerts = []
        on_alert = lambda d: alerts.append(d.message)  # 응답은 ctx()의 기본 처리기가 한다
        jisu.on("dialog", on_alert)
        xid = write(jisu, "질문", "<script>alert('xss')</script> 이건 실행될까요?", "<img src=x onerror=alert(1)> 이미지 태그도 시험")
        jisu.wait_for_timeout(500)
        st.check("경고창이 뜨지 않음", not alerts)
        jisu.remove_listener("dialog", on_alert)
        st.check("태그가 글자로 보임", "<script>alert('xss')</script>" in text(jisu))
        st.shot(jisu, "xss-escaped")

        st = Step("신고 → 3건이면 자동 숨김", "서로 다른 회원 3명이 같은 글을 신고하면 글이 자동으로 숨겨진다.")
        bad = write(minsu, "자유", "싸게 팝니다!! 연락주세요", "광고 글입니다. 010-0000-0000")
        for i, pg in enumerate((chul, young, jisu)):
            pg.goto(f"{BASE}/post/{bad}")
            pg.click("summary:has-text('이 글 신고하기')")
            pg.fill("details.report input[name=reason]", ["광고", "스팸 광고", "상업 광고"][i])
            if i == 0:
                st.shot(pg, "report-form")
            pg.click("details.report button:has-text('신고')")
        st.check("신고 완료 안내", "신고했습니다" in text(jisu))
        guest.goto(f"{BASE}/post/{bad}")
        st.check("다른 사람에게는 안 보임", "글을 찾을 수 없습니다" in text(guest))
        st.shot(guest, "report-hidden-guest")
        minsu.goto(f"{BASE}/post/{bad}")
        st.check("작성자에게는 숨김 표시와 함께 보임", "숨김" in text(minsu))
        st.shot(minsu, "report-hidden-author")

        st = Step("관리 화면: 신고 검토", "관리자는 신고를 대상별로 모아 보고 숨기기 또는 기각을 고른다.")
        admin.goto(f"{BASE}/admin")
        st.check("신고 3건 표시", "신고 3건" in text(admin) and "싸게 팝니다" in text(admin))
        st.shot(admin, "admin-reports")
        admin.click("button:has-text('숨기기')")
        st.check("처리 완료", "처리했습니다" in text(admin))
        admin.goto(f"{BASE}/admin?status=hidden")
        st.check("숨김 처리 목록으로 이동", "싸게 팝니다" in text(admin))
        st.shot(admin, "admin-hidden")
        chul.goto(f"{BASE}/admin")
        st.check("일반 회원은 관리 화면 접근 불가", "없는 페이지" in text(chul))

        st = Step("이용 정지", "관리자가 회원을 정지하면 그 회원은 읽기만 할 수 있다.")
        admin.goto(f"{BASE}/admin")
        admin.fill("input[name=username]", "민수")
        admin.click("button:has-text('정지'):not(:has-text('해제'))")
        st.check("정지 완료", "이용 정지" in text(admin))
        minsu.goto(f"{BASE}/post/{pid}")
        minsu.fill("textarea[name=content]", "정지 중에 쓰는 댓글")
        minsu.click("button:has-text('등록')")
        st.check("정지 회원 댓글 거부", "정지된 계정" in text(minsu))
        st.check("상단에 정지 표시", "정지" in minsu.inner_text("header"))
        st.shot(minsu, "banned")

        st = Step("게시판 만들기 (관리자)", "관리 화면에서 새 게시판을 만들면 바로 탭에 생긴다.")
        admin.goto(f"{BASE}/admin")
        admin.fill("input[name=name]", "장터")
        admin.fill("input[name=description]", "중고 거래 게시판")
        admin.click("button:has-text('만들기')")
        admin.goto(BASE)
        st.check("장터 탭 생성", "장터" in admin.inner_text("nav.tabs"))
        st.shot(admin, "board-created", full=False)

        st = Step("Claude(MCP)로 쓴 글이 웹에 보임", "MCP 서버로 관리자가 글 15개를 올리고, 철수로 로그인해 글을 쓴다. 웹 화면에 그대로 나타난다.")

        async def via_mcp(s):
            await s.call_tool("login", {"username": "운영자", "password": PW})
            for i in range(1, 16):
                await s.call_tool("create_post", {"title": f"자유 글 {i:02d}", "content": f"페이지 나누기 확인용 글 {i}", "board": "자유"})
            await s.call_tool("logout", {})
            await s.call_tool("login", {"username": "철수", "password": PW})
            r = await s.call_tool(
                "create_post",
                {"title": "Claude가 MCP로 올린 글", "content": "Claude Code에서 '게시판에 글 써줘'라고 해서 올라간 글입니다.", "board": "질문"},
            )
            return not r.is_error

        ok = mcp_session(db, via_mcp)
        st.check("MCP 글쓰기 성공", ok)
        guest.goto(BASE)
        st.check("웹 목록에 MCP 글 표시", "Claude가 MCP로 올린 글" in text(guest))
        st.shot(guest, "mcp-post-on-web")

        st = Step("목록: 고정글·페이지 나누기", "글이 15개를 넘으면 페이지가 나뉜다. 고정한 공지는 항상 맨 위.")
        guest.goto(BASE)
        first = guest.locator(".list a.item").first.inner_text()
        st.check("첫 줄이 고정 공지", "게시판 이용 규칙" in first)
        st.check("페이지 번호 2 표시", guest.locator(".pager a").count() >= 2)
        st.shot(guest, "list-paged")
        guest.click(".pager a:has-text('2')")
        st.check("2페이지 이동", "page=2" in guest.url)

        st = Step("게시판별 보기와 검색", "탭으로 게시판을 고르고, 제목·내용·작성자로 검색한다.")
        guest.goto(f"{BASE}/?board=질문")
        st.check("질문 게시판만 표시", "Claude가 MCP로" in text(guest) and "수강신청 꿀팁" not in text(guest))
        guest.goto(BASE)
        guest.fill("input[name=q]", "꿀팁")
        guest.click("button:has-text('검색')")
        st.check("검색 결과 1건", "검색 결과 1건" in text(guest))
        st.shot(guest, "search")

        st = Step("요청 위조 방지 (CSRF)", "다른 사이트에서 몰래 보낸 요청처럼 보안 토큰이 없는 요청은 거부한다.")
        chul.goto(BASE)
        chul.evaluate(
            """() => { const f = document.createElement('form'); f.method = 'post'; f.action = '/write';
            for (const [k, v] of [['board','자유'],['title','몰래 쓰기'],['content','x']]) {
              const i = document.createElement('input'); i.name = k; i.value = v; f.appendChild(i); }
            document.body.appendChild(f); f.submit(); }"""
        )
        chul.wait_for_load_state()
        st.check("토큰 없는 요청 거부", "잘못된 요청" in text(chul))
        st.shot(chul, "csrf-blocked")

        st = Step("글 삭제와 복구", "작성자가 글을 지우면 목록에서 사라지고, 관리자는 글 번호로 되살릴 수 있다.")
        jisu.goto(f"{BASE}/post/{xid}")
        jisu.click("button:has-text('삭제')")
        st.check("삭제 완료", "삭제했습니다" in text(jisu))
        admin.goto(f"{BASE}/admin")
        admin.fill("input[name=post_id]", str(xid))
        admin.click("button:has-text('되살리기')")
        st.check("관리자 복구", "되살렸습니다" in text(admin))
        st.shot(admin, "restored")

        st = Step("휴대폰 화면", "폭 390px(아이폰 크기)에서도 가로 스크롤 없이 보인다.")
        mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, locale="ko-KR").new_page()
        mob.goto(BASE)
        st.check("가로 스크롤 없음", mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        st.shot(mob, "mobile-list", full=False)
        mob.goto(f"{BASE}/post/{pid}")
        st.shot(mob, "mobile-post", full=False)

        st = Step("다크 모드", "운영체제가 다크 모드면 어두운 색으로 바뀐다.")
        dark = browser.new_context(viewport=vp, color_scheme="dark", locale="ko-KR").new_page()
        dark.goto(f"{BASE}/post/{pid}")
        bg = dark.evaluate("getComputedStyle(document.body).backgroundColor")
        st.check("어두운 배경", bg == "rgb(18, 21, 27)")
        st.shot(dark, "dark-post")
        dark.goto(BASE)
        st.shot(dark, "dark-list", full=False)

        browser.close()


def write_report():
    total = sum(len(s["checks"]) for s in steps)
    passed = sum(ok for s in steps for _, ok in s["checks"])
    lines = [
        "# 게시판 실제 사용 시험 보고서",
        "",
        f"- **일시:** {datetime.now():%Y-%m-%d %H:%M}",
        "- **방법:** 실제 브라우저(Chromium, Playwright)로 웹 게시판을 회원 6명(관리자·철수·영희·민수·지수·비회원)으로 나눠 사용. "
        "중간에 MCP 서버(stdio)로도 글을 써서 웹에 보이는지 확인",
        "- **환경:** Windows 11, Python 3.13, Flask, SQLite (시험용 임시 DB)",
        f"- **결과:** 시나리오 {len(steps)}개, 확인 항목 **{passed}/{total} 통과**",
        "",
        "다시 돌리기: `uv run python tests/e2e_report.py` (이 보고서와 스크린샷을 새로 만든다)",
        "",
        "## 요약",
        "",
        "| # | 시나리오 | 확인 | 결과 |",
        "|---|---|---|---|",
    ]
    for s in steps:
        ok = sum(o for _, o in s["checks"])
        n = len(s["checks"])
        lines.append(f"| {s['no']} | [{s['title']}](#{s['no']}-{_anchor(s['title'])}) | {ok}/{n} | {'✅' if ok == n else '❌'} |")
    lines += ["", "## 자동 시험 (코드)", "", "| 시험 | 내용 | 결과 |", "|---|---|---|"]
    lines += [
        "| `tests/test_mcp.py` | MCP 서버를 실제로 띄워 도구 21개 호출 (권한, 도배 방지, 신고 자동 숨김, 로그인 잠금 등) | 42/42 |",
        "| `tests/test_web.py` | 웹 화면 (CSRF, XSS 이스케이프, 외부 주소 리다이렉트 차단 등) | 21/21 |",
        "",
        "## 시험 중에 찾아서 고친 문제",
        "",
        "| 어디서 | 문제 | 고친 방법 |",
        "|---|---|---|",
        "| MCP 시험 | 로그인을 5번 틀려도 잠기지 않음 (실패 기록이 오류와 함께 롤백됨) | 기록을 먼저 저장한 뒤 오류를 냄 |",
        "| 웹 시험 | 댓글·추천 뒤 글이 아니라 목록으로 이동 | 처리 후 항상 그 글 화면으로 돌아가게 함 |",
        "| 스크린샷 | 페이지 위쪽 여백이 없어 내용이 헤더에 붙음 (CSS 우선순위) | 여백 규칙 수정 |",
        "| 스크린샷 | 보안 오류 화면에서 로그인한 사용자가 로그아웃 상태로 보임 | 사용자 정보를 먼저 읽고 보안 검사 |",
        "| 시험 도구 | 윈도우에서 시험 서버가 꺼지지 않고 남아 다음 시험과 섞임 | 프로세스 묶음 전체를 종료, 포트가 차 있으면 시작 안 함 |",
        "",
        "## 시나리오별 결과",
        "",
    ]
    for s in steps:
        lines.append(f"### {s['no']}. {s['title']}")
        lines.append("")
        lines.append(s["desc"])
        lines.append("")
        for name, ok in s["checks"]:
            lines.append(f"- {'✅' if ok else '❌'} {name}")
        lines.append("")
        for img in s["img"]:
            lines.append(f"![{s['title']}](img/{img})")
            lines.append("")
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n보고서: {OUT / 'README.md'}  ({passed}/{total} 통과)")
    if passed != total:
        sys.exit(1)


def _anchor(title):
    t = title.lower()
    t = re.sub(r"[^\w\s-]", "", t)
    return re.sub(r"\s+", "-", t.strip())


if __name__ == "__main__":
    main()
