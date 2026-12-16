"""
크롤러 차단 장치 모음 (/hard, /api 경로에만 적용)

1. 허니팟 차단      : 사람 눈에 안 보이는 링크(/hard/trap)를 따라오면 IP를 BAN_SECONDS 동안 차단
2. 요청 속도 제한   : 같은 IP가 RATE_WINDOW초 안에 RATE_LIMIT번 넘게 요청하면 429
3. 브라우저 헤더 검사: User-Agent 에 Mozilla, Accept-Language 헤더가 없으면 403
4. API 토큰 검사    : 페이지가 발급한 서명 토큰 + 세션 쿠키 + JS가 붙이는 헤더가 있어야 응답

[Selenium / 자동화 브라우저 탐지]
5. 헤드리스 UA 차단 : User-Agent 에 'Headless' (HeadlessChrome, HeadlessEdg) 가 있으면 403
6. JS 챌린지        : /hard 페이지를 보여주기 전에 '브라우저 확인 중' 페이지를 먼저 보냄.
                      JS 가 작업증명(PoW)을 풀고 브라우저 지문을 /api/verify 로 보내야 통과
                      (navigator.webdriver, chromedriver 의 cdc_ 변수, 플러그인 수, window.chrome 등)
7. 행동 검사        : 마우스 움직임 없이 '더 보기'를 누르면 봇으로 판정 (Selenium click() 은 마우스를 순간이동)
   → 한 번 봇으로 판정된 세션은 /hard, /api 전체 차단
"""

import base64
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

from flask import jsonify, make_response, render_template, request, session

SECRET = secrets.token_hex(16)  # 서버를 껐다 켜면 바뀜 → 이전 토큰/쿠키 무효

RATE_LIMIT = 15      # 허용 요청 수
RATE_WINDOW = 10     # 초
BAN_SECONDS = 60     # 허니팟 차단 시간 (연습용이라 짧게)
TOKEN_TTL = 120      # 토큰 유효 시간(초)
HUMAN_TTL = 600      # 챌린지 통과 후 유지 시간(초)
POW_MOD = 20000      # 작업증명 난이도: fnv1a(nonce + n) % POW_MOD == 0 인 n 찾기
MIN_MOUSE_MOVES = 3  # '더 보기' 클릭 전 최소 마우스 움직임 횟수

PROTECTED = ("/hard", "/api")

_hits: dict[str, deque] = defaultdict(deque)
_banned: dict[str, float] = {}


def _blocked(code: int, reason: str, **headers):
    if request.path.startswith("/api"):
        resp = make_response(jsonify({"error": reason, "status": code}), code)
    else:
        resp = make_response(render_template("hard/blocked.html", code=code, reason=reason), code)
    for k, v in headers.items():
        resp.headers[k.replace("_", "-")] = str(v)
    return resp


def ban(ip: str) -> None:
    _banned[ip] = time.time() + BAN_SECONDS


def init(app) -> None:
    app.secret_key = SECRET  # 세션 쿠키 서명용

    @app.before_request
    def guard():
        if not request.path.startswith(PROTECTED):
            return None
        ip = request.remote_addr or "?"
        now = time.time()

        # 1) 허니팟으로 차단된 IP
        until = _banned.get(ip, 0)
        if until > now:
            return _blocked(403, f"허니팟 링크를 따라와서 차단된 IP입니다. {int(until - now)}초 후 해제됩니다.")

        # 2) 요청 속도 제한 (슬라이딩 윈도우)
        q = _hits[ip]
        while q and q[0] <= now - RATE_WINDOW:
            q.popleft()
        if len(q) >= RATE_LIMIT:
            retry = int(q[0] + RATE_WINDOW - now) + 1
            return _blocked(429, f"요청이 너무 많습니다. {retry}초 후에 다시 시도하세요.", Retry_After=retry)
        q.append(now)

        # 3) 브라우저처럼 보이는 헤더인지
        ua = request.headers.get("User-Agent", "")
        if "Mozilla" not in ua or not request.headers.get("Accept-Language"):
            return _blocked(403, "브라우저가 아닌 요청으로 판단되었습니다. (User-Agent / Accept-Language 확인)")

        # 5) 헤드리스 브라우저
        if "Headless" in ua:
            return _blocked(403, f"헤드리스 브라우저로 감지되었습니다. (User-Agent: {ua})")

        # 6) 이미 봇으로 판정된 세션
        if session.get("bot"):
            return _blocked(403, "자동화 브라우저(봇)로 감지된 세션입니다: " + " / ".join(session["bot"]))

        # 7) JS 챌린지를 아직 통과하지 않았으면 확인 페이지부터
        if request.path.startswith("/hard") and request.path != "/hard/trap" and not is_human():
            return challenge_page()
        return None


# ---------------------------------------------------------------- 봇 탐지
def fnv1a(text: str) -> int:
    """32비트 FNV-1a 해시 (JS 쪽 구현과 같은 결과)."""
    h = 0x811C9DC5
    for b in text.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def is_human() -> bool:
    return session.get("human_until", 0) > time.time()


def flag_bot(reason: str) -> None:
    session["bot"] = session.get("bot", []) + [reason]
    session.pop("human_until", None)


def challenge_page():
    session["challenge"] = secrets.token_hex(8)
    html = render_template("hard/challenge.html", nonce=session["challenge"], mod=POW_MOD)
    return make_response(html, 403)


def detect_bot(signals: dict, ua: str) -> list[str]:
    """브라우저가 보낸 지문(signals)에서 자동화 흔적을 찾는다."""
    if not isinstance(signals, dict) or "webdriver" not in signals:
        return ["브라우저 지문 정보가 없습니다"]
    found = []
    if signals.get("webdriver"):
        found.append("navigator.webdriver = true")
    if signals.get("automation_props"):
        found.append("자동화 도구 흔적: " + ", ".join(map(str, signals["automation_props"]))[:120])
    is_chromium = "Chrome/" in ua or "Edg/" in ua
    if is_chromium and not signals.get("chrome_obj"):
        found.append("Chrome 인데 window.chrome 객체가 없음")
    if is_chromium and signals.get("plugins", 0) == 0:
        found.append("플러그인 0개 (헤드리스 의심)")
    if signals.get("languages", 0) == 0:
        found.append("navigator.languages 가 비어 있음")
    if signals.get("outer", 0) == 0:
        found.append("창 크기 0 (헤드리스 의심)")
    return found


def verify_challenge(data: dict) -> tuple[int, dict]:
    """/api/verify 처리. (상태코드, 응답 JSON)"""
    nonce = session.get("challenge")
    if not nonce or data.get("nonce") != nonce:
        return 400, {"error": "챌린지가 만료되었습니다. 새로고침하세요."}
    try:
        n = int(data.get("n"))
    except (TypeError, ValueError):
        return 403, {"error": "작업증명 값이 없습니다."}
    if fnv1a(f"{nonce}{n}") % POW_MOD != 0:
        return 403, {"error": "작업증명(PoW)이 틀렸습니다."}

    detected = detect_bot(data.get("signals"), request.headers.get("User-Agent", ""))
    session.pop("challenge", None)
    if detected:
        flag_bot("; ".join(detected))
        return 403, {"error": "자동화 브라우저로 감지되었습니다.", "signals": detected}
    session["human_until"] = time.time() + HUMAN_TTL
    return 200, {"ok": True}


# ---------------------------------------------------------------- API 토큰
def _sign(ts: str, sid: str) -> str:
    return hmac.new(SECRET.encode(), f"{ts}.{sid}".encode(), hashlib.sha256).hexdigest()[:32]


def issue_token() -> str:
    """페이지를 렌더링할 때 호출: 세션 ID를 만들고 그 세션에서만 유효한 토큰을 발급."""
    session.setdefault("sid", secrets.token_hex(8))
    ts = str(int(time.time()))
    return f"{ts}.{_sign(ts, session['sid'])}"


def check_api_request() -> str | None:
    """문제가 있으면 오류 메시지, 정상이면 None."""
    if not is_human():
        return "브라우저 확인(JS 챌린지)을 통과하지 않았습니다."
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        return "X-Requested-With 헤더가 없습니다."
    if "/hard/" not in request.headers.get("Referer", ""):
        return "Referer 가 이 사이트의 페이지가 아닙니다."
    sid = session.get("sid")
    if not sid:
        return "세션 쿠키가 없습니다. 페이지를 먼저 방문하세요."
    raw = request.headers.get("X-Page-Token", "")
    try:
        # JS 가 토큰 문자열을 뒤집은 뒤 base64 로 인코딩해서 보냄
        token = base64.b64decode(raw).decode()[::-1]
        ts, sig = token.split(".")
    except Exception:
        return "X-Page-Token 형식이 잘못되었습니다."
    if not hmac.compare_digest(sig, _sign(ts, sid)):
        return "토큰 서명이 맞지 않습니다."
    if time.time() - int(ts) > TOKEN_TTL:
        return "토큰이 만료되었습니다. 페이지를 새로고침하세요."
    return None
