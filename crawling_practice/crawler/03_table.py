"""
03. 표(table) 크롤링 -> CSV 저장

실행:  uv run crawler/03_table.py   (서버가 켜져 있어야 함)
"""

import csv
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URL = "http://127.0.0.1:5000/ranking"
OUT = Path(__file__).parent / "output" / "ranking.csv"

soup = BeautifulSoup(requests.get(URL, timeout=5).text, "html.parser")
table = soup.select_one("#ranking-table")

# 1) 헤더: thead 의 th 들
headers = [th.get_text(strip=True) for th in table.select("thead th")]
print("헤더:", headers)

# 2) 본문: tbody 의 tr 마다 td 들
rows = []
for tr in table.select("tbody tr"):
    cells = [td.get_text(strip=True) for td in tr.find_all("td")]
    row = dict(zip(headers, cells))
    # 숫자 정리
    row["평점"] = row["평점"].count("★")                       # "★★★☆☆" -> 3
    row["가격"] = int(row["가격"].replace(",", "").replace("원", ""))
    row["링크"] = tr.find("a")["href"]
    rows.append(row)

for r in rows:
    print(r)

# 3) CSV 저장 (엑셀에서 한글 안 깨지게 utf-8-sig)
OUT.parent.mkdir(exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print(f"\n저장 완료: {OUT}")
