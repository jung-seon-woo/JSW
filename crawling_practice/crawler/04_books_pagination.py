"""
04. 페이지네이션 + 상세 페이지 따라가기 -> JSON 저장

목록 1페이지 -> '다음' 링크가 없을 때까지 이동하며 수집하고,
각 책의 상세 페이지에 들어가서 ISBN, 쪽수 등 추가 정보를 가져온다.

실행:  uv run crawler/04_books_pagination.py   (서버가 켜져 있어야 함)
"""

import json
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "http://127.0.0.1:5000"
OUT = Path(__file__).parent / "output" / "books.json"
RATING = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

# Session: 연결을 재사용해서 여러 번 요청할 때 더 빠름
session = requests.Session()


def get_soup(url: str) -> BeautifulSoup:
    res = session.get(url, timeout=5)
    res.raise_for_status()
    time.sleep(0.2)  # 서버에 부담 주지 않도록 요청 사이에 쉬기 (예의!)
    return BeautifulSoup(res.text, "html.parser")


def parse_list_page(soup: BeautifulSoup, page_url: str) -> list[dict]:
    books = []
    for card in soup.select("article.book"):
        a = card.select_one(".book-title a")
        # class="star-rating Three" -> ["star-rating", "Three"] 에서 숫자 단어 꺼내기
        rating_word = [c for c in card.select_one(".star-rating")["class"] if c in RATING][0]
        books.append(
            {
                "title": a.get_text(strip=True),
                "url": urljoin(page_url, a["href"]),  # 상대경로 -> 절대경로
                "author": card.select_one(".author").get_text(strip=True),
                "price": int(card.select_one(".price").text.replace(",", "").replace("원", "")),
                "rating": RATING[rating_word],
                "in_stock": "in-stock" in card.select_one(".availability")["class"],
            }
        )
    return books


def parse_detail_page(soup: BeautifulSoup) -> dict:
    # <tr><th>ISBN</th><td>...</td></tr> 형태의 정보 표 -> dict
    info = {}
    for tr in soup.select("table.info-table tr"):
        info[tr.th.get_text(strip=True)] = tr.td.get_text(strip=True)
    return {
        "id": int(soup.select_one("#product")["data-book-id"]),
        "category": info["분야"],
        "isbn": info["ISBN"],
        "pages": int(info["쪽수"].replace("쪽", "")),
        "published": info["출간일"],
        "description": soup.select_one("#description").get_text(strip=True),
    }


def main():
    all_books = []
    url = f"{BASE}/books?page=1"

    # 1) 목록 페이지 순회: '다음' 버튼이 없어질 때까지
    while url:
        print(f"목록 수집: {url}")
        soup = get_soup(url)
        all_books.extend(parse_list_page(soup, url))

        next_link = soup.select_one(".pagination a.next")
        url = urljoin(url, next_link["href"]) if next_link else None

    print(f"\n목록에서 {len(all_books)}권 수집. 상세 페이지 방문 시작...\n")

    # 2) 상세 페이지 방문
    for i, book in enumerate(all_books, 1):
        detail = parse_detail_page(get_soup(book["url"]))
        book.update(detail)
        print(f"[{i:2}/{len(all_books)}] {book['title']} | {book['category']} | {book['pages']}쪽")

    # 3) 저장
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(all_books, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장 완료: {OUT}")

    # 4) 간단 분석
    in_stock = [b for b in all_books if b["in_stock"]]
    avg = sum(b["price"] for b in all_books) / len(all_books)
    print(f"재고 있는 책: {len(in_stock)}권 / 평균 가격: {avg:,.0f}원")


if __name__ == "__main__":
    main()
