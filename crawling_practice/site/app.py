"""
크롤링 연습용 가짜 쇼핑몰/뉴스 사이트 (Flask)

실행:  uv run site/app.py
접속:  http://127.0.0.1:5000

페이지 구성 (난이도 순)
  /                 메인 - 링크 모음
  /news             뉴스 목록 (find / find_all / select 기초, data-* 속성)
  /ranking          HTML 표(table) 크롤링
  /books?page=N     도서 목록 - 페이지네이션 (10권씩, 총 3페이지)
  /books/<id>       도서 상세 페이지 (목록 → 상세 따라가기)
  /secret           User-Agent 헤더가 없으면 403 (요청 헤더 연습)

  🔒 어려움 모드 (hard.py, protection.py)
  /hard             차단 장치 안내
  /hard/books       JS 동적 렌더링 + 토큰이 필요한 /api/books
  /hard/obfuscated  요청마다 바뀌는 class 이름 + 숨김 미끼 데이터
"""

import random

from flask import Flask, abort, render_template, request

import hard
import protection

app = Flask(__name__)
protection.init(app)  # /hard, /api 경로에 차단 장치 적용

# ---------------------------------------------------------------------------
# 가짜 데이터 (seed 고정 → 실행할 때마다 같은 데이터)
# ---------------------------------------------------------------------------
random.seed(42)

CATEGORIES = ["소설", "IT", "경제", "과학", "역사"]
RATING_WORDS = ["One", "Two", "Three", "Four", "Five"]
TITLE_A = ["파이썬", "달빛", "데이터", "우주", "조선", "투자", "알고리즘", "바다", "시간", "고양이"]
TITLE_B = ["입문", "여행", "비밀", "이야기", "완벽 가이드", "연대기", "실전", "산책", "탐구", "노트"]

BOOKS = []
for i in range(1, 31):
    BOOKS.append(
        {
            "id": i,
            "title": f"{random.choice(TITLE_A)} {random.choice(TITLE_B)} {i}",
            "author": random.choice(["김철수", "이영희", "박민수", "최지우", "정하늘"]),
            "category": random.choice(CATEGORIES),
            "price": random.randrange(9000, 45000, 500),
            "rating": random.randint(1, 5),
            "stock": random.choice([0, 3, 12, 25]),
            "isbn": f"979-11-{random.randint(1000, 9999)}-{random.randint(100, 999)}-{i % 10}",
            "pages": random.randint(120, 640),
            "published": f"20{random.randint(15, 26)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
            "description": "이 책은 크롤링 연습을 위해 만들어진 가상의 도서입니다. " * random.randint(1, 3),
        }
    )

NEWS = [
    {"id": 101, "category": "IT", "title": "새로운 파이썬 버전 출시", "date": "2026-12-15", "views": 1520, "summary": "성능이 크게 개선되었습니다.", "hot": True},
    {"id": 102, "category": "경제", "title": "연말 소비 심리 회복세", "date": "2026-12-14", "views": 830, "summary": "백화점 매출이 전년 대비 증가했습니다.", "hot": False},
    {"id": 103, "category": "과학", "title": "새로운 외계 행성 발견", "date": "2026-12-14", "views": 2210, "summary": "지구와 비슷한 크기의 행성입니다.", "hot": True},
    {"id": 104, "category": "IT", "title": "웹 크롤링, 어디까지 합법일까", "date": "2026-12-13", "views": 640, "summary": "robots.txt와 이용약관을 확인하세요.", "hot": False},
    {"id": 105, "category": "스포츠", "title": "시즌 마지막 경기 역전승", "date": "2026-12-12", "views": 1980, "summary": "9회말 끝내기 홈런이 터졌습니다.", "hot": True},
    {"id": 106, "category": "경제", "title": "금리 동결 발표", "date": "2026-12-11", "views": 1105, "summary": "시장은 예상된 결과라는 반응입니다.", "hot": False},
]

RANKING = sorted(BOOKS, key=lambda b: (-b["rating"], b["price"]))[:10]

PER_PAGE = 10

app.register_blueprint(hard.create_blueprint(BOOKS))


# ---------------------------------------------------------------------------
# 라우트
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/news")
def news():
    return render_template("news.html", news=NEWS)


@app.route("/ranking")
def ranking():
    return render_template("ranking.html", books=RANKING, words=RATING_WORDS)


@app.route("/books")
def books():
    page = request.args.get("page", 1, type=int)
    last_page = (len(BOOKS) + PER_PAGE - 1) // PER_PAGE
    if page < 1 or page > last_page:
        abort(404)
    start = (page - 1) * PER_PAGE
    return render_template(
        "books.html",
        books=BOOKS[start : start + PER_PAGE],
        page=page,
        last_page=last_page,
        words=RATING_WORDS,
    )


@app.route("/books/<int:book_id>")
def book_detail(book_id):
    book = next((b for b in BOOKS if b["id"] == book_id), None)
    if book is None:
        abort(404)
    return render_template("book_detail.html", book=book, words=RATING_WORDS)


@app.route("/secret")
def secret():
    # 브라우저처럼 보이지 않는 요청(requests 기본 UA 등)은 차단
    ua = request.headers.get("User-Agent", "")
    if "Mozilla" not in ua:
        return render_template("blocked.html", ua=ua), 403
    return render_template("secret.html")


@app.route("/robots.txt")
def robots():
    body = "User-agent: *\nDisallow: /admin\nDisallow: /hard/trap\nDisallow: /api/\nAllow: /\n"
    return body, 200, {"Content-Type": "text/plain; charset=utf-8"}


if __name__ == "__main__":
    app.run(debug=True)
