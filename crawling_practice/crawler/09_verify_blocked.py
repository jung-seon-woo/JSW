"""
09. 검증: 어려움 모드가 requests + BeautifulSoup 크롤러를 정말 막는지 자동 확인

평범한 bs4 크롤러가 시도할 만한 방법을 단계별로 시도하고,
'데이터를 못 가져왔으면 PASS(차단 성공)', '가져왔으면 FAIL(뚫림)' 로 판정한다.
마지막에 정상 브라우저 환경(자동화 흔적 없는 Chrome)에서는 보이는지도 확인한다.

실행:  uv run crawler/09_verify_blocked.py   (서버가 켜져 있어야 함)
주의:  마지막 허니팟 검사 때문에 실행 후 60초 동안 /hard 가 차단됩니다.
"""

import base64
import time

import requests
from bs4 import BeautifulSoup

from bot_challenge import CLEAN_SIGNALS, pass_challenge, solve_pow

BASE = "http://127.0.0.1:5000"
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
    "Accept-Language": "ko-KR,ko;q=0.9",
}
results: list[tuple[str, bool, str]] = []  # (검사 이름, 차단됐나, 근거)


def check(name: str, blocked: bool, evidence: str) -> None:
    results.append((name, blocked, evidence))
    print(f"  {'✅ 차단됨' if blocked else '❌ 뚫림  '}  {name}\n             └ {evidence}")


def get(url, session=None, **kw):
    """속도 제한(10초 15회)에 걸리지 않도록 천천히 요청 → 다른 차단 장치만 따로 검증."""
    time.sleep(0.8)
    return (session or requests).get(url, timeout=5, **kw)


# ---------------------------------------------------------------- 정답 데이터 준비
# 쉬운 모드(/books)에는 차단이 없으므로 여기서 '진짜 데이터'를 확보해 두고,
# 어려움 모드에서 같은 데이터가 새어 나오는지 비교한다.
truth: dict[str, int] = {}
for page in (1, 2, 3):
    soup = BeautifulSoup(requests.get(f"{BASE}/books?page={page}", timeout=5).text, "html.parser")
    for card in soup.select("article.book"):
        price = int(card.select_one(".price").text.replace(",", "").replace("원", ""))
        truth[card.select_one(".book-title").get_text(strip=True)] = price
print(f"정답 데이터: 쉬운 모드에서 {len(truth)}권 확보\n")


def leaked_titles(html: str) -> list[str]:
    return [t for t in truth if t in html]


# ---------------------------------------------------------------- A. 헤더 없는 기본 크롤러
print("[A] 헤더 없는 기본 requests + bs4")
for path in ("/hard/books", "/hard/obfuscated", "/api/books"):
    r = get(BASE + path)
    check(f"GET {path} (헤더 없음)", r.status_code == 403 and not leaked_titles(r.text),
          f"상태 {r.status_code}, 노출된 책 제목 {len(leaked_titles(r.text))}개")

# ---------------------------------------------------------------- A2. JS 챌린지
print("\n[A2] 브라우저 헤더를 붙인 bs4 크롤러 → JS 챌린지")
for path in ("/hard/books", "/hard/obfuscated"):
    r = get(BASE + path, headers=BROWSER)
    soup = BeautifulSoup(r.text, "html.parser")
    msg = soup.select_one("#challenge-msg")
    check(f"GET {path} (헤더 O, JS 실행 X)", msg is not None and not leaked_titles(r.text),
          f"상태 {r.status_code}, 화면 = '{msg.get_text(strip=True) if msg else '?'}', 책 제목 {len(leaked_titles(r.text))}개")


def try_verify(n_fn, signals):
    sess = requests.Session()
    sess.headers.update(BROWSER)
    soup = BeautifulSoup(get(f"{BASE}/hard", sess).text, "html.parser")
    nonce = soup.select_one('meta[name="challenge"]')["content"]
    mod = int(soup.select_one('meta[name="challenge-mod"]')["content"])
    time.sleep(0.8)
    return sess.post(f"{BASE}/api/verify", json={"nonce": nonce, "n": n_fn(nonce, mod), "signals": signals},
                     headers={"X-Requested-With": "XMLHttpRequest"}, timeout=5)


r = try_verify(lambda nonce, mod: 0, CLEAN_SIGNALS)
check("작업증명 없이 /api/verify 제출", r.status_code == 403, f"{r.status_code} {r.json().get('error')}")
r = try_verify(solve_pow, {})
check("작업증명 O, 브라우저 지문 없음", r.status_code == 403, f"{r.status_code} {r.json().get('signals')}")
r = try_verify(solve_pow, {**CLEAN_SIGNALS, "webdriver": True})
check("작업증명 O, navigator.webdriver = true (Selenium)", r.status_code == 403, f"{r.status_code} {r.json().get('signals')}")

# ---------------------------------------------------------------- B. 동적 페이지
# 여기서부터는 '챌린지를 파이썬으로 풀었다'고 가정하고, 그 뒤의 차단 장치를 하나씩 검증
print("\n[B] 챌린지를 통과한 bs4 크롤러 → 동적 페이지 /hard/books")
s = requests.Session()
s.headers.update(BROWSER)
time.sleep(0.8)
r = pass_challenge(s, BASE, "/hard/books")
soup = BeautifulSoup(r.text, "html.parser")
check("HTML 에 책 카드(article.book)가 있는가", len(soup.select("article.book")) == 0,
      f"상태 {r.status_code}, article.book {len(soup.select('article.book'))}개, "
      f"#app = '{soup.select_one('#app').get_text(strip=True)}'")
check("HTML 원문 어디에든 책 제목이 들어 있는가", not leaked_titles(r.text),
      f"원문 {len(r.text):,}자 중 책 제목 {len(leaked_titles(r.text))}개")
prices = [p for p in truth.values() if f"{p:,}원" in soup.get_text()]
check("화면 텍스트에 가격이 있는가", not prices, f"가격 {len(prices)}개 발견")

# ---------------------------------------------------------------- C. API 직접 호출
print("\n[C] API(/api/books)를 찾아내서 직접 호출 (JS 분석 없이)")
api = f"{BASE}/api/books"
r = get(api, s)
check("쿠키만 있고 추가 헤더 없음", r.status_code == 401, f"{r.status_code} {r.json().get('error')}")

ajax = {"X-Requested-With": "XMLHttpRequest", "Referer": f"{BASE}/hard/books"}
r = get(api, s, headers=ajax)
check("AJAX 헤더 + Referer, 토큰 없음", r.status_code == 401, f"{r.status_code} {r.json().get('error')}")

raw_token = soup.select_one('meta[name="page-token"]')["content"]
r = get(api, s, headers={**ajax, "X-Page-Token": raw_token})
check("<meta> 토큰을 그대로 사용 (JS 가공 안 함)", r.status_code == 401, f"{r.status_code} {r.json().get('error')}")

r = get(api, s, headers={**ajax, "X-Page-Token": base64.b64encode(raw_token.encode()).decode()})
check("토큰을 base64 만 하고 뒤집지 않음", r.status_code == 401, f"{r.status_code} {r.json().get('error')}")

good = base64.b64encode(raw_token[::-1].encode()).decode()
r = get(api, headers={**BROWSER, **ajax, "X-Page-Token": good})  # 세션 없이 (쿠키 없음)
check("올바른 토큰이지만 세션 쿠키 없음", r.status_code == 401, f"{r.status_code} {r.json().get('error')}")

other = requests.Session()
other.headers.update(BROWSER)
time.sleep(0.8)
pass_challenge(other, BASE, "/hard/books")  # 다른 세션 (챌린지는 통과)
r = get(api, other, headers={**ajax, "X-Page-Token": good})
check("다른 세션의 쿠키로 토큰 재사용", r.status_code == 401, f"{r.status_code} {r.json().get('error')}")

r = get(api, other, params={"offset": 8}, headers={**ajax, "X-Page-Token": base64.b64encode(
    BeautifulSoup(get(f"{BASE}/hard/books", other).text, "html.parser")
    .select_one('meta[name="page-token"]')["content"][::-1].encode()).decode()})
check("올바른 토큰 + 마우스 움직임 없이 '더 보기' (행동 검사)", r.status_code == 403,
      f"{r.status_code} {r.json().get('error')}")
r = get(f"{BASE}/hard/books", other)
check("행동 검사에 걸린 세션이 계속 긁을 수 있는가", r.status_code == 403,
      f"이후 /hard/books = {r.status_code}, '{BeautifulSoup(r.text, 'html.parser').select_one('#reason').get_text(strip=True)[:45]}...'")

# ---------------------------------------------------------------- D. 난독화 페이지
print("\n[D] 난독화 페이지 /hard/obfuscated 를 평소처럼 파싱")
r1 = get(f"{BASE}/hard/obfuscated", s)
r2 = get(f"{BASE}/hard/obfuscated", s)
soup1, soup2 = BeautifulSoup(r1.text, "html.parser"), BeautifulSoup(r2.text, "html.parser")

cards = soup1.select("section > div")
check("카드 수를 그대로 세면 화면(10개)과 같은가", len(cards) != 10, f"bs4 가 센 카드 {len(cards)}개 (숨긴 광고 포함)")

wrong = total = 0
for card in cards:
    divs = card.find_all("div", recursive=False)
    title = divs[0].get_text(strip=True)
    if title in truth:
        total += 1
        naive = divs[2].get_text(strip=True).replace("원", "")
        wrong += int(naive) != truth[title]
check("가격을 get_text() 로 읽으면 맞는가", wrong == total and total > 0, f"{total}권 중 {wrong}권 가격이 틀림")

cls = cards[0]["class"][0]
check("1회차 class 이름으로 2회차 페이지를 찾을 수 있는가", soup2.select_one(f".{cls}") is None,
      f"1회차 class '.{cls}' → 2회차에서 {len(soup2.select('.' + cls))}개 발견")

# ---------------------------------------------------------------- E. 속도 제한
print("\n[E] 쉬지 않고 연속 요청 (빠른 크롤러)")
time.sleep(10)  # 앞 단계에서 쓴 요청 수 초기화
codes = [s.get(f"{BASE}/hard", timeout=5).status_code for _ in range(25)]
first_429 = codes.index(429) + 1 if 429 in codes else None
check("25번 연속 요청이 모두 통과하는가", first_429 is not None,
      f"{first_429}번째 요청부터 429, 통과 {codes.count(200)}번 / 차단 {codes.count(429)}번")

# ---------------------------------------------------------------- F. 허니팟
print("\n[F] 페이지의 모든 링크를 따라가는 크롤러 (허니팟)")
time.sleep(11)
soup = BeautifulSoup(get(f"{BASE}/hard", s).text, "html.parser")
followed = []
for a in soup.select("main a[href]"):
    code = get(BASE + a["href"], s).status_code
    followed.append(f"{a['href']}={code}")
after = get(f"{BASE}/hard/books", s).status_code
check("숨김 링크를 따라간 뒤에도 계속 긁을 수 있는가", after == 403,
      f"{', '.join(followed)} → 이후 /hard/books = {after}")

# ---------------------------------------------------------------- 대조군: 정상 브라우저 환경
# 사람이 쓰는 브라우저와 같은 환경(창 크기 있음, webdriver/cdc_ 흔적 없음)에서는 정상으로 보여야 한다.
# 실제 사람을 자동으로 흉내 낼 수는 없으므로, 자동화 흔적을 모두 지운 Chrome 으로 대신 확인한다.
print("\n[대조군] 정상 브라우저 환경에서는 보이는가")
print("  허니팟 차단이 풀릴 때까지 대기 중... (60초)")
time.sleep(61)
browser_ok = None
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait

    opts = webdriver.ChromeOptions()
    for arg in ("--headless=new", "--lang=ko-KR", "--window-size=1200,900",
                "--disable-blink-features=AutomationControlled",
                "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"):
        opts.add_argument(arg)
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    driver = webdriver.Chrome(options=opts)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source":
        "for (const o of [window, document]) for (const k of Object.getOwnPropertyNames(o))"
        " if (/^\\$?cdc_/.test(k)) delete o[k];"})
    try:
        driver.get(f"{BASE}/hard/books")
        WebDriverWait(driver, 15).until(
            lambda d: d.find_elements(By.CSS_SELECTOR, "article.book") or d.find_elements(By.ID, "reason"))
        n = len(driver.find_elements(By.CSS_SELECTOR, "article.book"))
        browser_ok = n > 0
        print(f"  {'✅' if browser_ok else '❌'} 챌린지 통과 후 책 {n}권 표시")
    finally:
        driver.quit()
except Exception as e:  # Chrome 이 없거나 실행 실패
    print("  브라우저 확인을 건너뜀:", e)

# ---------------------------------------------------------------- 요약
passed = sum(b for _, b, _ in results)
print("\n" + "=" * 60)
print(f"bs4 크롤러 차단 검사: {passed} / {len(results)} 통과")
for name, b, _ in results:
    if not b:
        print("  ❌ 뚫린 항목:", name)
if browser_ok is not None:
    print(f"정상 브라우저 환경에서 표시: {'예' if browser_ok else '아니오'}")
print("=" * 60)
