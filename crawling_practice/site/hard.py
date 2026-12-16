"""
어려움 모드 페이지 (모두 protection.py 의 차단 장치가 적용됨)

  /hard              안내 페이지 (+ 숨겨진 허니팟 링크)
  /hard/books        동적 페이지: HTML 에는 빈 틀만 있고, JS 가 /api/books 를 불러와 그림
  /api/books         JSON API: 토큰·쿠키·헤더 검사 + 응답을 base64 로 인코딩
  /hard/obfuscated   난독화 페이지: 요청마다 class 이름이 바뀌고, 숨김 미끼 데이터가 섞임
  /hard/trap         허니팟: 들어오면 IP 차단
  /api/verify        JS 챌린지 결과(작업증명 + 브라우저 지문) 제출
"""

import base64
import json
import random
import secrets

from flask import Blueprint, jsonify, render_template, request

import protection


def _rand_class() -> str:
    return "c" + secrets.token_hex(3)


def create_blueprint(books: list[dict]) -> Blueprint:
    bp = Blueprint("hard", __name__)

    @bp.route("/hard")
    def index():
        return render_template("hard/index.html")

    # ------------------------------------------------------------ 동적 페이지 + API
    @bp.route("/hard/books")
    def dynamic_books():
        return render_template("hard/books.html", token=protection.issue_token())

    @bp.route("/api/books")
    def api_books():
        error = protection.check_api_request()
        if error:
            return jsonify({"error": error, "status": 401}), 401

        offset = request.args.get("offset", 0, type=int)

        # 행동 검사: '더 보기'(offset > 0)는 사람이 마우스를 움직여 누른 것이어야 함
        if offset > 0:
            try:
                moves = int(request.headers.get("X-Interaction", "0"))
            except ValueError:
                moves = 0
            if moves < protection.MIN_MOUSE_MOVES:
                protection.flag_bot(f"마우스 움직임 없이 '더 보기' 클릭 (움직임 {moves}회)")
                return jsonify({"error": "사람의 행동 패턴이 아닙니다. 봇으로 판정되었습니다.", "status": 403}), 403

        limit = min(request.args.get("limit", 8, type=int), 8)  # 한 번에 최대 8권
        items = [
            {k: b[k] for k in ("id", "title", "author", "category", "price", "rating", "stock")}
            for b in books[offset : offset + limit]
        ]
        next_offset = offset + limit if offset + limit < len(books) else None
        payload = {"items": items, "next_offset": next_offset, "total": len(books)}
        # 응답 본문도 한 번 감싸서 보냄 (JS 에서 atob 으로 풀어야 함)
        encoded = base64.b64encode(json.dumps(payload, ensure_ascii=False).encode()).decode()
        return jsonify({"v": 1, "data": encoded})

    @bp.route("/api/verify", methods=["POST"])
    def api_verify():
        code, body = protection.verify_challenge(request.get_json(silent=True) or {})
        return jsonify(body), code

    # ------------------------------------------------------------ 난독화 페이지
    @bp.route("/hard/obfuscated")
    def obfuscated():
        styles = []    # (class, css)
        cards = []

        hidden_cls = [_rand_class() for _ in range(3)]          # display:none 클래스 여러 개
        for c in hidden_cls:
            styles.append((c, "display:none"))

        sample = random.sample(books, 10)
        decoy_at = random.randrange(len(sample) + 1)
        entries = [(b, False) for b in sample]
        entries.insert(decoy_at, ({"title": "[광고] 지금 바로 구매하세요", "author": "광고주", "price": 990}, True))

        for book, is_decoy in entries:
            # 가격 숫자를 한 글자씩 span 으로 쪼개고, CSS order 로 순서를 섞고, 가짜 숫자를 끼워 넣음
            digits = str(book["price"])
            spans = []
            for pos, d in enumerate(digits):
                cls = _rand_class()
                styles.append((cls, f"order:{pos}"))
                spans.append((cls, d))
            for _ in range(random.randint(1, 3)):
                spans.append((random.choice(hidden_cls), str(random.randint(0, 9))))
            random.shuffle(spans)

            cards.append(
                {
                    "cls": random.choice(hidden_cls) if is_decoy else _rand_class(),
                    "title_cls": _rand_class(),
                    "author_cls": _rand_class(),
                    "price_cls": _rand_class(),
                    "title": book["title"],
                    "author": book["author"],
                    "price_spans": spans,
                }
            )

        random.shuffle(styles)
        return render_template("hard/obfuscated.html", cards=cards, styles=styles)

    # ------------------------------------------------------------ 허니팟
    @bp.route("/hard/trap")
    def trap():
        protection.ban(request.remote_addr or "?")
        return render_template(
            "hard/blocked.html",
            code=403,
            reason=f"허니팟에 걸렸습니다! 사람에게는 보이지 않는 링크입니다. {protection.BAN_SECONDS}초 동안 차단됩니다.",
        ), 403

    return bp
