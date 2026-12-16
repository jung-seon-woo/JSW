"""
12. Firecrawl API 로 어려움 모드가 어디까지 뚫리는지 확인

Firecrawl 은 클라우드 서비스라서 내 PC 의 127.0.0.1 에 접근할 수 없습니다.
먼저 연습 사이트를 터널로 잠시 공개해야 합니다. 예)
    cloudflared tunnel --url http://127.0.0.1:5000      → https://xxxx.trycloudflare.com
    ngrok http 5000                                     → https://xxxx.ngrok-free.app
※ 터널을 쓰면 서버에는 모든 방문자가 127.0.0.1 로 보이므로, 속도 제한·허니팟 차단이 모두에게 공유됩니다.

실행 (PowerShell):
    $env:FIRECRAWL_API_KEY = "fc-..."
    uv run crawler/12_firecrawl_test.py https://xxxx.trycloudflare.com
    uv run crawler/12_firecrawl_test.py https://xxxx.trycloudflare.com --stealth   (Firecrawl 스텔스 프록시 사용)

크레딧: scrape 1회당 1크레딧 이상 (스텔스 프록시는 더 많이 소모). 이 스크립트는 scrape 4번을 호출합니다.
"""

import os
import sys

import requests
from bs4 import BeautifulSoup

API = "https://api.firecrawl.dev/v2/scrape"


def scrape(url: str, stealth: bool, **options) -> dict:
    body = {"url": url, "formats": ["markdown", "html", "links"], "waitFor": 5000, **options}
    if stealth:
        body["proxy"] = "stealth"
    r = requests.post(
        API,
        headers={"Authorization": f"Bearer {os.environ['FIRECRAWL_API_KEY']}"},
        json=body,
        timeout=180,
    )
    data = r.json()
    if not data.get("success"):
        raise RuntimeError(f"Firecrawl 오류 {r.status_code}: {data.get('error') or data}")
    return data["data"]


def truth_from_easy_mode(base: str) -> dict[str, int]:
    """차단 없는 쉬운 모드에서 정답(제목 → 가격) 확보."""
    truth = {}
    for page in (1, 2, 3):
        soup = BeautifulSoup(requests.get(f"{base}/books?page={page}", timeout=10).text, "html.parser")
        for card in soup.select("article.book"):
            truth[card.select_one(".book-title").get_text(strip=True)] = int(
                card.select_one(".price").text.replace(",", "").replace("원", "")
            )
    return truth


def report(name: str, data: dict, truth: dict[str, int]) -> None:
    md = data.get("markdown", "") or ""
    status = data.get("metadata", {}).get("statusCode")
    titles = [t for t in truth if t in md]
    blocked = next((w for w in ("헤드리스", "자동화 브라우저", "봇으로 판정", "브라우저를 확인하고",
                                "요청이 너무 많습니다", "허니팟", "브라우저가 아닌") if w in md), None)
    print(f"\n[{name}]  HTTP {status}")
    print(f"  책 제목 {len(titles)}개 수집" + (f"  / 차단·확인 화면 문구: '{blocked}'" if blocked else ""))
    print("  markdown 앞부분:", md[:300].replace("\n", " ⏎ "))


def main():
    if len(sys.argv) < 2 or "FIRECRAWL_API_KEY" not in os.environ:
        sys.exit(__doc__)
    base = sys.argv[1].rstrip("/")
    stealth = "--stealth" in sys.argv
    truth = truth_from_easy_mode(base)
    print(f"정답 데이터 {len(truth)}권 확보 / 스텔스 프록시: {stealth}")

    # 1) 동적 페이지 첫 화면 (JS 챌린지 + 동적 렌더링 + API 토큰)
    report("1. /hard/books 첫 화면", scrape(f"{base}/hard/books", stealth), truth)

    # 2) '더 보기' 클릭 (행동 검사)
    actions = [{"type": "wait", "milliseconds": 4000}]
    for _ in range(3):
        actions += [{"type": "click", "selector": "#more"}, {"type": "wait", "milliseconds": 1500}]
    report("2. /hard/books + '더 보기' 3번 클릭", scrape(f"{base}/hard/books", stealth, actions=actions), truth)

    # 3) 난독화 페이지: markdown 이 화면과 같은지
    data = scrape(f"{base}/hard/obfuscated", stealth)
    report("3. /hard/obfuscated", data, truth)
    md = data.get("markdown", "") or ""
    shown = [t for t in truth if t in md]
    correct = [t for t in shown if f"{truth[t]}원" in md]
    print(f"  가격이 화면과 같게 나온 책: {len(correct)} / {len(shown)}")
    print(f"  숨긴 광고 카드가 섞였나: {'예' if '[광고]' in md else '아니오'}")

    # 4) 허니팟: Firecrawl 이 숨김 링크를 링크 목록에 포함하는지 (crawl 하면 따라갈 후보)
    data = scrape(f"{base}/hard", stealth)
    links = data.get("links", []) or []
    print(f"\n[4. /hard 링크 목록]  {len(links)}개")
    print("  숨김 허니팟 링크 /hard/trap 포함:", "예 (crawl 하면 걸릴 수 있음)" if any("/hard/trap" in l for l in links) else "아니오")


if __name__ == "__main__":
    main()
