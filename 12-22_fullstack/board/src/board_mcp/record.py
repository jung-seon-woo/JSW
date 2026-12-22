"""웹 게시판 화면을 실제 브라우저(Chromium)로 녹화한다.

AI 에이전트가 "영상 찍어서 올려줘" 같은 요청을 받았을 때 "영상이 없다"고 끝내지 않고
실제 화면을 녹화해 게시판에 올릴 수 있게 하려는 도구다.

    uv run board-record                 # 자동 둘러보기 녹화 (글을 쓰거나 바꾸지 않음)
    uv run board-record --post 3        # 3번 글 화면을 녹화
    uv run board-record --manual        # 녹화 중인 브라우저를 띄우고 사용자가 직접 조작, 창을 닫으면 저장

녹화 파일은 DB 옆 recordings 폴더(~/.board-mcp/recordings)에 .webm으로 저장되고,
웹 화면이 켜져 있으면 http://127.0.0.1:5000/media/<파일 이름> 으로 재생된다.
게시글 내용에 이 주소를 넣으면 글 화면에 영상 플레이어가 붙는다.
"""

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from . import service

DEFAULT_URL = "http://127.0.0.1:{}".format(os.environ.get("BOARD_WEB_PORT", "5000"))
SIZE = {"width": 1280, "height": 800}


def recordings_dir() -> Path:
    return service.db_path().parent / "recordings"


def _alive(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def _scroll(page, steps=6, pause=0.35):
    for _ in range(steps):
        page.mouse.wheel(0, 250)
        time.sleep(pause)


def _tour(page, base: str, post_id: int | None):
    """글·댓글을 바꾸지 않는 둘러보기: 목록 → 게시판 탭 → 글 → 검색."""
    page.goto(base)
    time.sleep(1.5)
    if post_id:
        page.goto(f"{base}/post/{post_id}")
        time.sleep(1.5)
        _scroll(page)
        time.sleep(1.5)
        return
    for name in ("공지", "자유", "질문"):
        tab = page.locator("a.tab", has_text=name).first
        if tab.count():
            tab.click()
            time.sleep(1.2)
    page.goto(base)
    time.sleep(0.8)
    first = page.locator("a[href^='/post/']").first
    if first.count():
        first.click()
        time.sleep(1.5)
        _scroll(page)
        time.sleep(1.2)
    search = page.locator("input[name=q]").first
    if search.count():
        page.goto(base)
        search = page.locator("input[name=q]").first
        search.click()
        search.type("점심", delay=120)
        search.press("Enter")
        time.sleep(1.5)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="board-record", description="웹 게시판 화면을 녹화해 .webm으로 저장한다")
    p.add_argument("--url", default=DEFAULT_URL, help=f"게시판 주소 (기본 {DEFAULT_URL})")
    p.add_argument("--post", type=int, help="이 번호의 글 화면만 녹화")
    p.add_argument("--manual", action="store_true", help="사용자가 직접 조작하는 녹화. 브라우저 창을 닫으면 저장")
    p.add_argument("--headed", action="store_true", help="자동 녹화도 브라우저 창을 보이게 실행")
    p.add_argument("--name", help="파일 이름 (확장자 빼고). 기본: board-날짜시각")
    a = p.parse_args(argv)
    base = a.url.rstrip("/")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("playwright가 없습니다. 저장소에서 `uv sync` 후 `uv run playwright install chromium`을 실행하세요.")

    if not _alive(base):
        sys.exit(f"{base} 에 웹 게시판이 켜져 있지 않습니다. 먼저 다른 창에서 `uv run board-web`을 실행하세요.")

    out_dir = recordings_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    name = "".join(c for c in (a.name or f"board-{datetime.now():%Y%m%d-%H%M%S}") if c.isalnum() or c in "-_")
    target = out_dir / f"{name}.webm"

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(headless=not (a.manual or a.headed))
        except Exception as e:
            sys.exit(f"브라우저를 띄우지 못했습니다: {e}\n`uv run playwright install chromium`을 실행하세요.")
        ctx = browser.new_context(viewport=SIZE, record_video_dir=str(out_dir), record_video_size=SIZE, locale="ko-KR")
        page = ctx.new_page()
        if a.manual:
            page.goto(f"{base}/post/{a.post}" if a.post else base)
            print("녹화 중입니다. 브라우저에서 보여줄 화면을 직접 조작하고, 끝나면 브라우저 창을 닫으세요.", flush=True)
            try:
                page.wait_for_event("close", timeout=0)
            except Exception:
                pass
        else:
            _tour(page, base, a.post)
        video = page.video
        try:
            ctx.close()
        except Exception:
            pass
        browser.close()
        src = Path(video.path())
        src.replace(target)

    print(json.dumps(
        {"file": str(target), "url": f"{base}/media/{target.name}", "hint":"게시글 내용에 url을 넣으면 글 화면에서 재생됩니다"},
        ensure_ascii=False,
    ))


if __name__ == "__main__":
    main()
