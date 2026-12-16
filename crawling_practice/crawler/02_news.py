"""
02. 실제 요청 보내서 크롤링 - 뉴스 목록

먼저 다른 터미널에서 서버 실행:  uv run site/app.py
실행:  uv run crawler/02_news.py
"""

import requests
from bs4 import BeautifulSoup

URL = "http://127.0.0.1:5000/news"

# 1) HTML 가져오기
res = requests.get(URL, timeout=5)
res.raise_for_status()          # 200 이 아니면 예외 발생
print("상태 코드:", res.status_code)

# 2) 파싱
soup = BeautifulSoup(res.text, "html.parser")
print("페이지 제목:", soup.title.get_text())

# 3) 반복되는 단위(뉴스 1건)를 먼저 찾고, 그 안에서 세부 항목 추출 ← 크롤링의 기본 패턴
items = soup.select("li.news-item")
print(f"뉴스 {len(items)}건\n")

news_list = []
for item in items:
    news = {
        "id": int(item["data-id"]),                               # data-* 속성
        "category": item["data-category"],
        "title": item.select_one("a.title").get_text(strip=True),
        "link": item.select_one("a.title")["href"],
        "summary": item.select_one("p.summary").get_text(strip=True),
        "date": item.select_one(".date").get_text(strip=True),
        "views": int(item.select_one(".views").get_text().replace(",", "")),  # "1,520" -> 1520
        "hot": item.select_one(".badge") is not None,              # 있을 수도/없을 수도 있는 요소
    }
    news_list.append(news)

for n in news_list:
    hot = "🔥" if n["hot"] else "  "
    print(f"{hot} [{n['category']}] {n['title']} ({n['date']}, 조회 {n['views']:,})")

# 4) 가공: 조회수 TOP 3, IT 뉴스만
print("\n조회수 TOP 3:")
for n in sorted(news_list, key=lambda x: x["views"], reverse=True)[:3]:
    print(f"  {n['views']:>6,}  {n['title']}")

print("\nIT 뉴스:", [n["title"] for n in news_list if n["category"] == "IT"])
