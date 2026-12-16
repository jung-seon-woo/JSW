"""
05. 요청 헤더(User-Agent) - 차단 우회 연습

/secret 페이지는 User-Agent 에 'Mozilla' 가 없으면 403 을 돌려준다.
requests 의 기본 User-Agent 는 'python-requests/x.x' 라서 막힌다.

실행:  uv run crawler/05_headers.py   (서버가 켜져 있어야 함)
"""

import requests
from bs4 import BeautifulSoup

URL = "http://127.0.0.1:5000/secret"

# 1) 헤더 없이 요청 -> 403
res = requests.get(URL, timeout=5)
soup = BeautifulSoup(res.text, "html.parser")
print("[헤더 없음] 상태 코드:", res.status_code)
print("  서버 메시지:", soup.select_one("h2").get_text(strip=True))
print("  보낸 UA:", soup.select_one("#your-ua").get_text(strip=True))

# 2) 브라우저처럼 User-Agent 지정 -> 200
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    )
}
res = requests.get(URL, headers=headers, timeout=5)
soup = BeautifulSoup(res.text, "html.parser")
print("\n[UA 지정] 상태 코드:", res.status_code)
print("  비밀 코드:", soup.select_one("#secret-code").get_text(strip=True))

# 3) robots.txt 확인 습관 들이기
print("\n[robots.txt]")
print(requests.get("http://127.0.0.1:5000/robots.txt", timeout=5).text)
