"""
11. 검증: Selenium 탐지가 실제로 Selenium 을 막는지 자동 확인

여러 가지 Selenium 설정(기본 → 흔히 쓰는 탐지 회피 옵션)으로 /hard/books 에 접속해서
어느 차단 장치에 걸리는지 확인한다.

  [1] 헤드리스 기본                         → 헤드리스 UA 검사에 걸려야 함
  [2] 헤드리스 + User-Agent 위장            → JS 챌린지(navigator.webdriver)에 걸려야 함
  [3] 창 모드(일반 Chrome 창)               → JS 챌린지(navigator.webdriver)에 걸려야 함
  [4] UA 위장 + AutomationControlled 끄기   → navigator.webdriver 는 숨겨지지만 chromedriver 의 cdc_ 변수에 걸려야 함
  [5] [4] + CDP 로 cdc_ 변수까지 삭제       → 챌린지는 통과하지만 행동 검사('더 보기')에 걸려야 함
  [한계] [5] + ActionChains 로 마우스를 여러 번 움직여서 클릭 → 사람 흉내를 내면 뚫린다는 것을 확인

실행:  uv run crawler/11_verify_selenium_blocked.py   (서버가 켜져 있어야 함, 약 1분)
"""

import time

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

BASE = "http://127.0.0.1:5000"
NORMAL_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def make_driver(headless=True, fake_ua=False, stealth=False, remove_cdc=False):
    opts = webdriver.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    else:
        opts.add_argument("--window-position=-2400,-2400")  # 창은 띄우되 화면 밖으로
    opts.add_argument("--lang=ko-KR")
    opts.add_argument("--window-size=1200,900")
    opts.add_experimental_option("prefs", {"intl.accept_languages": "ko-KR,ko"})
    if fake_ua:
        opts.add_argument(f"--user-agent={NORMAL_UA}")
    if stealth:
        # 흔히 쓰이는 탐지 회피 옵션: navigator.webdriver 를 false 로, '자동화 제어 중' 표시 제거
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
    driver = webdriver.Chrome(options=opts)
    if remove_cdc:
        # 페이지 스크립트보다 먼저 실행되는 코드로 chromedriver 가 심은 cdc_ 변수를 지움
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": """
            for (const k of Object.getOwnPropertyNames(window)) if (/^\\$?cdc_/.test(k)) delete window[k];
            for (const k of Object.getOwnPropertyNames(document)) if (/^\\$?cdc_/.test(k)) delete document[k];
        """})
    return driver


def attempt(driver, human_mouse=False) -> tuple[str, str]:
    """(결과, 근거). 결과: 'UA' / '챌린지' / '행동' / '뚫림' / '기타'"""
    for _ in range(3):
        driver.get(f"{BASE}/hard/books")
        try:
            WebDriverWait(driver, 15).until(
                lambda d: d.find_elements(By.CSS_SELECTOR, "article.book") or d.find_elements(By.ID, "reason")
            )
        except TimeoutException:
            return "기타", "15초 안에 아무것도 표시되지 않음"
        reason = driver.find_elements(By.ID, "reason")
        if reason and "요청이 너무 많습니다" in reason[0].text:
            time.sleep(10)
            continue
        break

    reason = driver.find_elements(By.ID, "reason")
    if reason:
        text = reason[0].text
        signals = [li.text for li in driver.find_elements(By.CSS_SELECTOR, "#signals li")]
        kind = "UA" if "헤드리스" in text else "챌린지"
        return kind, text if not signals else f"{text} → {', '.join(signals)}"

    # 챌린지 통과 → '더 보기' 클릭으로 행동 검사
    more = driver.find_element(By.ID, "more")
    WebDriverWait(driver, 5).until(lambda d: more.is_displayed())
    if human_mouse:
        # 사람처럼: 화면 여기저기를 거쳐 버튼까지 여러 번에 나눠 이동한 뒤 클릭
        actions = ActionChains(driver, duration=50)
        body = driver.find_element(By.TAG_NAME, "h2")
        actions.move_to_element(body)
        for dx, dy in [(30, 10), (60, 25), (40, 30), (20, 15), (10, 5)]:
            actions.move_by_offset(dx, dy)
        actions.move_to_element(more).pause(0.2).click().perform()
    else:
        more.click()  # Selenium 기본 클릭: 마우스가 버튼 위로 순간이동
    WebDriverWait(driver, 10).until(
        lambda d: len(d.find_elements(By.CSS_SELECTOR, "article.book")) > 8 or "오류" in d.find_element(By.ID, "status").text
    )
    status = driver.find_element(By.ID, "status").text
    if "봇으로 판정" in status:
        return "행동", status
    return "뚫림", f"챌린지·행동 검사 모두 통과 → {status}"


CASES = [
    # (이름, make_driver 인자, attempt 인자, 기대 결과)
    ("헤드리스 기본", dict(headless=True), {}, "UA"),
    ("헤드리스 + User-Agent 위장", dict(headless=True, fake_ua=True), {}, "챌린지"),
    ("창 모드 (일반 Chrome 창)", dict(headless=False), {}, "챌린지"),
    ("UA 위장 + AutomationControlled 끄기", dict(headless=True, fake_ua=True, stealth=True), {}, "챌린지"),
    ("위 설정 + CDP 로 cdc_ 변수 삭제", dict(headless=True, fake_ua=True, stealth=True, remove_cdc=True), {}, "행동"),
]
LIMIT_CASE = ("[한계] 위 설정 + ActionChains 로 사람처럼 마우스 이동",
              dict(headless=True, fake_ua=True, stealth=True, remove_cdc=True), dict(human_mouse=True))

LABEL = {"UA": "헤드리스 UA 검사", "챌린지": "JS 챌린지(브라우저 지문)", "행동": "행동 검사(마우스)", "뚫림": "뚫림", "기타": "기타"}


def run(name, drv_kw, att_kw):
    driver = make_driver(**drv_kw)
    try:
        return attempt(driver, **att_kw)
    finally:
        driver.quit()
        time.sleep(2)


results = []
for i, (name, drv_kw, att_kw, expected) in enumerate(CASES, 1):
    print(f"\n[{i}] {name}")
    kind, evidence = run(name, drv_kw, att_kw)
    ok = kind == expected
    results.append(ok)
    print(f"  {'✅' if ok else '❌'} 결과: {LABEL[kind]} (기대: {LABEL[expected]})")
    print(f"     └ {evidence}")

print(f"\n{LIMIT_CASE[0]}")
kind, evidence = run(*LIMIT_CASE)
print(f"  결과: {LABEL[kind]}")
print(f"     └ {evidence}")

print("\n" + "=" * 60)
print(f"Selenium 차단 검사: {sum(results)} / {len(results)} 통과")
if kind == "뚫림":
    print("한계: 마우스 움직임까지 흉내 내면 통과됨 → 클라이언트 쪽 탐지는 완벽하지 않다")
print("=" * 60)
