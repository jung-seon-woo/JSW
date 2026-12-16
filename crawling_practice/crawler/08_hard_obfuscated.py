"""
08. 난독화 페이지 공략: class 이름 대신 '구조'와 'CSS 규칙'으로 읽기

  - class 이름은 매번 바뀌므로 쓰지 않는다 → section > div 처럼 구조(위치)로 찾는다
  - <style> 을 파싱해서 display:none 인 class(숨김)와 order 값(표시 순서)을 알아낸다
  - 숨김 요소는 버리고, 남은 숫자를 order 순서로 정렬하면 화면에 보이는 가격이 된다

실행:  uv run crawler/08_hard_obfuscated.py   (서버가 켜져 있어야 함)
"""

import re

import requests
from bs4 import BeautifulSoup

from bot_challenge import pass_challenge

URL = "http://127.0.0.1:5000/hard/obfuscated"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
    "Accept-Language": "ko-KR,ko;q=0.9",
}


def parse_css(soup: BeautifulSoup) -> tuple[set[str], dict[str, int]]:
    """<style> 에서 숨김 class 집합과 class → order 값을 뽑는다."""
    css = "".join(s.get_text() for s in soup.find_all("style"))
    hidden, order = set(), {}
    for cls, body in re.findall(r"\.([\w-]+)\s*\{([^}]*)\}", css):
        body = body.replace(" ", "")
        if "display:none" in body:
            hidden.add(cls)
        if m := re.search(r"order:(\d+)", body):
            order[cls] = int(m.group(1))
    return hidden, order


def is_hidden(tag, hidden: set[str]) -> bool:
    classes = set(tag.get("class", []))
    style = tag.get("style", "").replace(" ", "")
    return bool(classes & hidden) or "display:none" in style


def visible_price(price_div, hidden, order) -> int:
    spans = [s for s in price_div.find_all("span") if not is_hidden(s, hidden) and s.get_text().isdigit()]
    spans.sort(key=lambda s: order.get(s["class"][0], 0))
    return int("".join(s.get_text() for s in spans))


session = requests.Session()
session.headers.update(HEADERS)
html = pass_challenge(session, "http://127.0.0.1:5000", "/hard/obfuscated").text  # JS 챌린지 먼저 통과
soup = BeautifulSoup(html, "html.parser")
hidden, order = parse_css(soup)
print(f"숨김 class {len(hidden)}개, order 규칙 {len(order)}개 발견\n")

books = []
for card in soup.select("section > div"):
    if is_hidden(card, hidden):
        print("  (숨김 카드 건너뜀:", card.find("div").get_text(strip=True), ")")
        continue
    title_div, author_div, price_div = card.find_all("div", recursive=False)  # 위치로 구분
    books.append(
        {
            "title": title_div.get_text(strip=True),
            "author": author_div.get_text(strip=True),
            "price": visible_price(price_div, hidden, order),
            "raw_price_text": price_div.get_text(strip=True),
        }
    )

print()
for b in books:
    print(f"{b['title']:<20} {b['author']}  {b['price']:>7,}원   (그냥 읽으면: {b['raw_price_text']})")
print(f"\n총 {len(books)}권")
