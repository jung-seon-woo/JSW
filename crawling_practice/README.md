# BeautifulSoup 크롤링 연습

로컬에서 띄우는 **연습용 사이트(Flask)** 와, 그 사이트를 **requests + BeautifulSoup** 으로 크롤링하는 예제 모음입니다.

## 설치

```bash
uv sync
```

## 1. 연습용 사이트 실행 (터미널 1)

```bash
uv run site/app.py
```

브라우저에서 http://127.0.0.1:5000 접속 → 개발자도구(F12)로 HTML 구조를 먼저 살펴보세요.

| 주소 | 연습 내용 |
|---|---|
| `/news` | find / find_all / select, `data-*` 속성, 있을 수도 없는 요소(HOT 배지) |
| `/ranking` | `<table>` 파싱 → CSV 저장 |
| `/books?page=N` | 페이지네이션 (총 3페이지), class 값에서 정보 꺼내기 |
| `/books/<id>` | 목록 → 상세 페이지 따라가기 |
| `/secret` | User-Agent 헤더 없으면 403 |
| `/robots.txt` | 크롤링 규칙 |
| 🔒 `/hard/...` | **어려움 모드**: 아래 참고 |

## 2. 크롤링 예제 실행 (터미널 2)

```bash
uv run crawler/01_bs4_basics.py        # 서버 없이도 실행 가능 (HTML 문자열 파싱)
uv run crawler/02_news.py
uv run crawler/03_table.py             # → crawler/output/ranking.csv
uv run crawler/04_books_pagination.py  # → crawler/output/books.json
uv run crawler/05_headers.py
```

## 3. 🔒 어려움 모드 (크롤러 차단 장치)

`/hard`, `/api` 경로에만 적용됩니다. 기존 쉬운 페이지는 그대로입니다. (`site/protection.py`, `site/hard.py`)

| 차단 장치 | 동작 | 공략 힌트 |
|---|---|---|
| 브라우저 헤더 검사 | User-Agent 에 Mozilla, Accept-Language 없으면 **403** | 헤더 붙이기 |
| 요청 속도 제한 | 10초에 15번 넘게 요청하면 **429** + `Retry-After` | 요청 사이 쉬기, 429 이면 기다렸다 재시도 |
| 허니팟 | `display:none` 숨김 링크 `/hard/trap` 를 따라오면 **60초 IP 차단** | 안 보이는 링크 거르기, robots.txt 지키기 |
| 동적 렌더링 `/hard/books` | HTML 에는 빈 `#app` 뿐, JS 가 `/api/books` 로 데이터를 불러옴 | 개발자도구 Network 탭에서 API 찾기 |
| API 토큰 `/api/books` | `<meta>` 토큰(뒤집어서 base64) + 세션 쿠키 + `X-Requested-With` + Referer 필요, 2분 뒤 만료. 응답도 base64 | 페이지의 JS 를 읽고 그대로 흉내 내기 |
| **헤드리스 감지** | User-Agent 에 `HeadlessChrome`/`HeadlessEdg` 가 있으면 403 | UA 위장 |
| **JS 챌린지** | '브라우저 확인 중' 페이지: 작업증명(PoW) + 브라우저 지문(`navigator.webdriver`, chromedriver `cdc_` 변수, 플러그인, `window.chrome`, 창 크기) | PoW 를 직접 풀고 지문 위조 (`bot_challenge.py`) |
| **행동 검사** | 마우스 움직임 없이 '더 보기'를 누르면 봇 판정 → 세션 전체 차단 | 마우스 이동 흉내 |
| 난독화 `/hard/obfuscated` | 요청마다 class 이름이 바뀜, 가격 숫자를 CSS `order` 로 섞고 숨긴 가짜 숫자·광고 카드 삽입 | class 대신 구조로 찾기, `<style>` 파싱 |

```bash
uv run crawler/06_hard_blocked.py         # 평범한 bs4 크롤러가 막히는 모습
uv run crawler/06_hard_blocked.py --trap  # 허니팟 체험 (60초 동안 /hard 차단됨)
uv run crawler/07_hard_api.py             # 공략: 세션 + 토큰 + 헤더로 API 직접 호출
uv run crawler/08_hard_obfuscated.py      # 공략: CSS 규칙으로 숨김/순서 해석
uv run crawler/09_verify_blocked.py       # 검증: bs4 크롤러가 정말 막히는지 24개 항목 자동 확인 (약 3분)
uv run crawler/10_selenium_bypass.py      # Selenium(실제 브라우저)으로 크롤링 → 지금은 Selenium 탐지에 막힘
uv run crawler/10_selenium_bypass.py --show  # 브라우저 창을 띄워서 동작 구경 (Selenium 탐지 추가 후에는 막힘)
uv run crawler/11_verify_selenium_blocked.py # 검증: Selenium 5가지 설정이 각각 어느 장치에 막히는지 (약 1분)
uv run crawler/12_firecrawl_test.py <공개URL> # Firecrawl API 로 어디까지 뚫리는지 (터널 + API 키 필요)
```

> `bot_challenge.py` 는 07·08·09 가 JS 챌린지를 파이썬으로 통과할 때 쓰는 도우미입니다.
> 알려진 한계: 키보드만으로 '더 보기'를 누르는 사람도 행동 검사에 걸립니다. 마우스 움직임까지 흉내 내는 봇은 통과합니다 (11번의 [한계] 항목).

> 먼저 06 을 실행해 보고, 07·08 을 보기 전에 브라우저 개발자도구로 직접 공략법을 찾아보세요.

## 도전 과제

1. `/news` 에서 HOT 뉴스만 골라 조회수 합계 구하기
2. `/books` 전체에서 **품절**인 책 제목만 출력하기
3. 분야(category)별 평균 가격을 dict 로 만들기
4. 평점 4 이상 & 2만원 이하 책을 CSV 로 저장하기
5. `site/app.py` 의 HTML 구조(class 이름 등)를 바꿔 보고, 크롤러가 어떻게 깨지는지 확인하기
