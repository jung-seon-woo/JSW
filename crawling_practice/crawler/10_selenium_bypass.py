"""
10. Selenium 으로 어려움 모드 우회하기

Selenium 은 '진짜 브라우저'를 코드로 조종한다. 그래서
  - 헤더 검사      : 브라우저가 알아서 User-Agent / Accept-Language 를 보냄
  - 동적 렌더링    : 브라우저가 JS 를 실행해서 화면을 그려 줌
  - API 토큰       : 페이지의 JS 가 토큰·쿠키·헤더를 알아서 처리
  - 난독화         : 브라우저가 CSS 를 적용한 '보이는 결과'를 읽을 수 있음
  - 허니팟         : is_displayed() 로 사람 눈에 안 보이는 링크를 걸러냄
  - 속도 제한      : 이것만은 직접 천천히 + 429 처리

※ 사이트에 'Selenium 탐지'(헤드리스 UA, JS 챌린지, 행동 검사)를 추가한 뒤로는
  이 기본 Selenium 코드도 막힙니다. 어떤 신호로 막혔는지 출력하고 종료합니다.
  → 11_verify_selenium_blocked.py 에서 여러 Selenium 설정이 막히는지 한꺼번에 검증

실행:  uv run crawler/10_selenium_bypass.py          (헤드리스: 창 없이 실행)
       uv run crawler/10_selenium_bypass.py --show   (브라우저 창을 띄워서 동작 구경)
서버가 켜져 있어야 합니다:  uv run site/app.py

브라우저 드라이버(chromedriver 등)는 Selenium Manager 가 자동으로 내려받습니다.
"""

import sys
import time

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

BASE = "http://127.0.0.1:5000"
HEADLESS = "--show" not in sys.argv


# ---------------------------------------------------------------- 브라우저 준비
def make_driver() -> webdriver.Remote:
    """Chrome 을 먼저 시도하고, 없으면 Edge 사용."""
    for name, Options, Driver in (
        ("Chrome", webdriver.ChromeOptions, webdriver.Chrome),
        ("Edge", webdriver.EdgeOptions, webdriver.Edge),
    ):
        opts = Options()
        if HEADLESS:
            opts.add_argument("--headless=new")
        opts.add_argument("--lang=ko-KR")  # Accept-Language: ko-KR
        opts.add_argument("--window-size=1200,900")
        opts.add_experimental_option("prefs", {"intl.accept_languages": "ko-KR,ko"})
        try:
            driver = Driver(options=opts)
            print(f"브라우저: {name} ({'헤드리스' if HEADLESS else '창 표시'})")
            return driver
        except WebDriverException as e:
            print(f"{name} 실행 실패: {e.msg.splitlines()[0] if e.msg else e}")
    raise SystemExit("Chrome / Edge 둘 다 실행할 수 없습니다.")


class Blocked(Exception):
    pass


def open_page(driver, url: str, ready_css: str) -> None:
    """페이지를 열고, JS 챌린지가 끝나 ready_css 가 나타날 때까지 기다린다.
    차단 화면(#reason)이 나오면 Blocked 예외. 429 면 잠시 쉬고 재시도."""
    for _ in range(5):
        driver.get(url)
        WebDriverWait(driver, 15).until(
            lambda d: d.find_elements(By.CSS_SELECTOR, ready_css) or d.find_elements(By.ID, "reason")
        )
        reason = driver.find_elements(By.ID, "reason")
        if not reason:
            return
        text = reason[0].text
        signals = [li.text for li in driver.find_elements(By.CSS_SELECTOR, "#signals li")]
        if "요청이 너무 많습니다" in text:
            print("  429 속도 제한 → 10초 대기")
            time.sleep(10)
            continue
        raise Blocked(text + ("".join(f"\n      - {s}" for s in signals)))
    raise Blocked("속도 제한이 풀리지 않습니다.")


# ---------------------------------------------------------------- 1. 동적 페이지
def crawl_dynamic(driver) -> list[dict]:
    print("\n[1] 동적 페이지 /hard/books")
    # JS 챌린지 → 새로고침 → JS 가 책 카드를 그릴 때까지 기다림 (requests 로는 영원히 안 생기는 요소)
    open_page(driver, f"{BASE}/hard/books", "article.book")
    wait = WebDriverWait(driver, 10)
    print("  첫 화면 로딩 완료:", driver.find_element(By.ID, "status").text)

    # '더 보기' 버튼이 사라질 때까지 클릭
    while True:
        more = driver.find_element(By.ID, "more")
        if not more.is_displayed():
            break
        before = len(driver.find_elements(By.CSS_SELECTOR, "article.book"))
        more.click()
        try:
            wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, "article.book")) > before
                       or "오류" in d.find_element(By.ID, "status").text)
        except TimeoutException:
            pass
        status = driver.find_element(By.ID, "status").text
        print("  더 보기 →", status)
        if "오류 429" in status:      # 속도 제한에 걸리면 쉬었다가 다시 클릭
            time.sleep(10)
        elif "봇으로 판정" in status:  # 행동 검사에 걸림
            raise Blocked(status)
        elif "오류" in status:        # 토큰 만료 등 → 새로고침부터 다시
            return crawl_dynamic(driver)
        time.sleep(0.5)

    # 다 그려진 HTML 을 bs4 로 파싱 (Selenium + bs4 조합)
    soup = BeautifulSoup(driver.page_source, "html.parser")
    books = []
    for card in soup.select("article.book"):
        author, category = card.select_one(".author").get_text(strip=True).split(" · ")
        books.append(
            {
                "title": card.select_one(".book-title").get_text(strip=True),
                "author": author,
                "category": category,
                "rating": card.select_one(".star-rating").get_text().count("★"),
                "price": int(card.select_one(".price").get_text().replace(",", "").replace("원", "")),
                "in_stock": card.select_one(".availability").get_text(strip=True) == "재고 있음",
            }
        )
    print(f"  수집 완료: {len(books)}권")
    return books


# ---------------------------------------------------------------- 2. 난독화 페이지
def crawl_obfuscated(driver) -> list[dict]:
    print("\n[2] 난독화 페이지 /hard/obfuscated")
    open_page(driver, f"{BASE}/hard/obfuscated", "section > div")

    books = []
    for card in driver.find_elements(By.CSS_SELECTOR, "section > div"):
        if not card.is_displayed():                       # CSS 로 숨긴 광고 카드 제외
            print("  숨김 카드 건너뜀")
            continue
        title, author, price_box = card.find_elements(By.XPATH, "./div")
        # 보이는 숫자만, 화면에 그려진 x 좌표 순서대로 → CSS order 로 섞어 둔 순서가 복원됨
        digits = [s for s in price_box.find_elements(By.TAG_NAME, "span")
                  if s.is_displayed() and s.text.isdigit()]
        digits.sort(key=lambda s: s.location["x"])
        books.append(
            {
                "title": title.text,
                "author": author.text,
                "price": int("".join(s.text for s in digits)),
            }
        )
    print(f"  수집 완료: {len(books)}권 (class 이름은 전혀 사용하지 않음)")
    return books


# ---------------------------------------------------------------- 3. 허니팟 피하기
def visible_links_only(driver) -> list[str]:
    print("\n[3] 링크 따라가기 (허니팟 피하기)")
    open_page(driver, f"{BASE}/hard", "main a")

    safe = []
    for a in driver.find_elements(By.CSS_SELECTOR, "main a[href]"):
        href = a.get_attribute("href")
        rect = a.rect
        on_screen = rect["x"] >= 0 and rect["y"] >= 0 and rect["width"] > 0
        if a.is_displayed() and on_screen:
            safe.append(href)
            print(f"  따라감   {href}")
        else:
            print(f"  건너뜀   {href}  ← 화면에 안 보이는 링크 (허니팟)")

    # robots.txt 도 확인하는 습관
    robots = requests.get(f"{BASE}/robots.txt", timeout=5).text
    disallow = [line.split(":", 1)[1].strip() for line in robots.splitlines() if line.startswith("Disallow")]
    safe = [h for h in safe if not any(h.replace(BASE, "").startswith(d) for d in disallow)]

    for href in safe:
        time.sleep(1)
        driver.get(href)
    driver.get(f"{BASE}/hard/books")
    banned = bool(driver.find_elements(By.ID, "reason"))
    print("  모든 안전한 링크 방문 후 차단 여부:", "차단됨 ❌" if banned else "정상 ✅")
    return safe


# ---------------------------------------------------------------- 정답과 비교
def verify(dynamic: list[dict], obfuscated: list[dict]) -> None:
    """차단이 없는 쉬운 모드(/books)의 데이터와 비교해서 정확도 확인."""
    truth = {}
    for page in (1, 2, 3):
        soup = BeautifulSoup(requests.get(f"{BASE}/books?page={page}", timeout=5).text, "html.parser")
        for card in soup.select("article.book"):
            truth[card.select_one(".book-title").get_text(strip=True)] = int(
                card.select_one(".price").text.replace(",", "").replace("원", "")
            )

    def score(books):
        return sum(truth.get(b["title"]) == b["price"] for b in books)

    print("\n" + "=" * 60)
    print(f"동적 페이지  : {len(dynamic)}권 수집, 가격 일치 {score(dynamic)}/{len(dynamic)}  (전체 {len(truth)}권)")
    print(f"난독화 페이지: {len(obfuscated)}권 수집, 가격 일치 {score(obfuscated)}/{len(obfuscated)}")
    print("=" * 60)
    for b in dynamic[:3]:
        print(f"  {b['title']} / {b['author']} / {b['category']} / {b['price']:,}원 / ★{b['rating']}")
    print("  ...")


def main():
    driver = make_driver()
    try:
        dynamic = crawl_dynamic(driver)
        obfuscated = crawl_obfuscated(driver)
        visible_links_only(driver)
        verify(dynamic, obfuscated)
    except Blocked as e:
        print(f"\n⛔ Selenium 이 탐지되어 차단되었습니다:\n   {e}")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
