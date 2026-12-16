"""
07. 동적 페이지 공략: 브라우저가 하는 일을 그대로 흉내 내서 API 호출하기

공략 순서 (브라우저 개발자도구 → Network 탭에서 /api/books 요청을 살펴보면 보임)
  0) JS 챌린지 통과: 작업증명을 파이썬으로 풀고, 깨끗한 브라우저 지문을 지어내서 제출 (bot_challenge.py)
  1) Session 으로 페이지를 방문 → 세션 쿠키 + <meta name="page-token"> 획득
  2) 페이지의 JS 를 읽어서 토큰 가공 방법을 파악: 문자열을 뒤집고 base64 인코딩
  3) JS 가 붙이는 헤더(X-Requested-With, X-Page-Token, Referer)를 똑같이 붙여 요청
     + '더 보기' 행동 검사용 X-Interaction(마우스 움직임 횟수)도 그럴듯한 값으로 위조
  4) 응답의 data 를 base64 디코딩 → JSON
  5) 429 가 오면 Retry-After 만큼 쉬고, 401(토큰 만료)이 오면 페이지를 다시 방문

실행:  uv run crawler/07_hard_api.py   (서버가 켜져 있어야 함)
"""

import base64
import json
import random
import time

import requests
from bs4 import BeautifulSoup

from bot_challenge import pass_challenge

BASE = "http://127.0.0.1:5000"
PAGE = f"{BASE}/hard/books"

session = requests.Session()
session.headers.update(
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
        "Accept-Language": "ko-KR,ko;q=0.9",
    }
)


def get(url: str, **kwargs) -> requests.Response:
    """429 가 오면 Retry-After 만큼 기다렸다가 다시 요청."""
    while True:
        r = session.get(url, timeout=5, **kwargs)
        if r.status_code != 429:
            return r
        wait = int(r.headers.get("Retry-After", 5))
        print(f"  429 속도 제한 → {wait}초 대기")
        time.sleep(wait)


def fetch_token() -> str:
    """챌린지를 통과하고 페이지를 방문해 쿠키를 받고, JS 와 같은 방식으로 토큰을 가공."""
    r = pass_challenge(session, BASE, "/hard/books")
    r.raise_for_status()
    raw = BeautifulSoup(r.text, "html.parser").select_one('meta[name="page-token"]')["content"]
    return base64.b64encode(raw[::-1].encode()).decode()


def fetch_books() -> list[dict]:
    token = fetch_token()
    print("세션 쿠키:", list(session.cookies.keys()), "/ 토큰 획득 완료")

    books, offset = [], 0
    while offset is not None:
        r = get(
            f"{BASE}/api/books",
            params={"offset": offset, "limit": 8},
            headers={
                "X-Requested-With": "XMLHttpRequest",
                "X-Page-Token": token,
                "Referer": PAGE,
                "X-Interaction": str(random.randint(15, 60)),  # 마우스를 움직인 척
            },
        )
        if r.status_code == 401:
            print("  401:", r.json()["error"], "→ 토큰 재발급")
            token = fetch_token()
            continue
        r.raise_for_status()

        data = json.loads(base64.b64decode(r.json()["data"]).decode("utf-8"))
        books.extend(data["items"])
        print(f"  offset={offset:>2} → {len(data['items'])}권 (누적 {len(books)}/{data['total']})")
        offset = data["next_offset"]
        time.sleep(0.5)  # 예의상 쉬기
    return books


if __name__ == "__main__":
    books = fetch_books()
    print()
    for b in books[:5]:
        print(f"{b['id']:>2}. {b['title']} / {b['author']} / {b['price']:,}원 / ★{b['rating']}")
    print(f"... 총 {len(books)}권")
