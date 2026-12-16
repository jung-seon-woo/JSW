"""
06. 어려움 모드: 평범한 requests + bs4 크롤러가 어떻게 막히는지 확인

실행:  uv run crawler/06_hard_blocked.py           (서버가 켜져 있어야 함)
       uv run crawler/06_hard_blocked.py --trap    (허니팟까지 체험 → 60초 동안 IP 차단됨!)
"""

import sys
import time

import requests
from bs4 import BeautifulSoup

from bot_challenge import pass_challenge

BASE = "http://127.0.0.1:5000"
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
    "Accept-Language": "ko-KR,ko;q=0.9",
}


def title(n, text):
    print(f"\n[{n}] {text}\n" + "-" * 60)


# 1) 헤더 검사
title(1, "헤더 없이 /hard/books 요청")
r = requests.get(f"{BASE}/hard/books", timeout=5)
print("상태 코드:", r.status_code)
print("이유:", BeautifulSoup(r.text, "html.parser").select_one("#reason").get_text(strip=True))

# 2) JS 챌린지
title(2, "브라우저 헤더를 붙이면... '브라우저 확인 중' 페이지")
r = requests.get(f"{BASE}/hard/books", headers=BROWSER, timeout=5)
soup = BeautifulSoup(r.text, "html.parser")
print("상태 코드:", r.status_code)
print("화면 내용:", soup.select_one("#challenge-msg").get_text(strip=True))
print("→ JS 가 작업증명을 풀고 브라우저 지문을 보내야 통과. bs4 는 JS 를 실행하지 못한다.")

# 2-1) 동적 렌더링 (챌린지를 파이썬으로 풀었다고 가정)
title("2-1", "챌린지를 통과해도... 책이 없다 (동적 렌더링)")
s = requests.Session()
s.headers.update(BROWSER)
r = pass_challenge(s, BASE, "/hard/books")
soup = BeautifulSoup(r.text, "html.parser")
print("상태 코드:", r.status_code)
print("article.book 개수:", len(soup.select("article.book")))
print("#app 안의 내용:", soup.select_one("#app").get_text(strip=True))
print("→ 데이터는 브라우저에서 JavaScript 가 /api/books 를 호출해서 채운다.")

# 3) API 직접 호출 (토큰 없이)
title(3, "/api/books 를 토큰 없이 직접 호출")
r = s.get(f"{BASE}/api/books", timeout=5)
print("상태 코드:", r.status_code, "/", r.json()["error"])

# 4) 난독화
title(4, "/hard/obfuscated 를 평소처럼 긁으면")
r = s.get(f"{BASE}/hard/obfuscated", timeout=5)
soup = BeautifulSoup(r.text, "html.parser")
cards = soup.select("section > div")
first = cards[0].find_all("div")
print(f"카드 수: {len(cards)}  (화면에는 10개 → 숨긴 광고 카드가 섞여 있음)")
print("첫 카드 class:", cards[0]["class"], "→ 새로고침마다 바뀜")
print("첫 카드 가격을 get_text() 로 읽으면:", first[2].get_text(strip=True), "→ 가짜 숫자가 섞이고 순서도 뒤죽박죽")

# 5) 속도 제한
title(5, "쉬지 않고 연속 요청")
for i in range(1, 21):
    r = s.get(f"{BASE}/hard", timeout=5)
    if r.status_code == 429:
        print(f"{i}번째 요청에서 429! Retry-After = {r.headers['Retry-After']}초")
        break
else:
    print("429 가 나오지 않았습니다.")

# 6) 허니팟 (선택)
if "--trap" in sys.argv:
    time.sleep(int(r.headers.get("Retry-After", 0)))
    title(6, "페이지의 모든 링크를 따라가는 크롤러")
    soup = BeautifulSoup(s.get(f"{BASE}/hard", timeout=5).text, "html.parser")
    for a in soup.select("main a[href]"):
        r = s.get(BASE + a["href"], timeout=5)
        print(f"{r.status_code}  {a['href']}  ({a.get_text(strip=True)})")
        if r.status_code == 403:
            print("→ display:none 으로 숨긴 링크를 따라갔다가 차단됨. 이제 /hard 전체가 60초 동안 403.")
            break
