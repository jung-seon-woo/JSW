"""
JS 챌린지를 requests 로 통과하는 도우미 (07, 08, 09 에서 사용)

챌린지 페이지의 JS 가 하는 일을 파이썬으로 똑같이 한다.
  1) <meta name="challenge"> 에서 nonce 를 읽고
  2) fnv1a(nonce + n) % MOD == 0 인 n 을 찾고 (작업증명)
  3) '깨끗한' 브라우저 지문을 지어내서 /api/verify 에 POST

→ 교훈: 클라이언트(JS)가 보내는 지문은 서버가 확인할 방법이 없으므로 얼마든지 위조할 수 있다.
"""

import time

import requests
from bs4 import BeautifulSoup

CLEAN_SIGNALS = {
    "webdriver": False,
    "automation_props": [],
    "plugins": 5,
    "languages": 2,
    "chrome_obj": True,
    "outer": 1920 * 1080,
}


def fnv1a(text: str) -> int:
    h = 0x811C9DC5
    for b in text.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def solve_pow(nonce: str, mod: int) -> int:
    n = 0
    while fnv1a(f"{nonce}{n}") % mod != 0:
        n += 1
    return n


def _get(session: requests.Session, url: str) -> requests.Response:
    while True:
        r = session.get(url, timeout=5)
        if r.status_code != 429:
            return r
        time.sleep(int(r.headers.get("Retry-After", 5)))


def pass_challenge(session: requests.Session, base: str, page: str = "/hard", signals: dict | None = None) -> requests.Response:
    """챌린지를 통과한 뒤 page 를 다시 요청해서 그 응답을 돌려준다."""
    r = _get(session, base + page)
    soup = BeautifulSoup(r.text, "html.parser")
    meta = soup.select_one('meta[name="challenge"]')
    if meta is None:  # 이미 통과한 세션
        return r

    nonce = meta["content"]
    mod = int(soup.select_one('meta[name="challenge-mod"]')["content"])
    n = solve_pow(nonce, mod)

    while True:
        res = session.post(
            f"{base}/api/verify",
            json={"nonce": nonce, "n": n, "signals": signals or CLEAN_SIGNALS},
            headers={"X-Requested-With": "XMLHttpRequest", "Referer": base + page},
            timeout=5,
        )
        if res.status_code != 429:
            break
        time.sleep(int(res.headers.get("Retry-After", 5)))
    if res.status_code != 200:
        raise RuntimeError(f"챌린지 실패: {res.status_code} {res.json()}")
    return _get(session, base + page)
