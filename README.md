# JSW

## 2026-12-22 작업 정리 (6일차)

| 폴더 | 내용 | 스택 |
|---|---|---|
| [`12-22_board`](12-22_board) | 회원제 게시판: MCP 서버(도구 21개) + 사용 방법 skill을 Claude Code 플러그인으로 배포, 같은 데이터를 쓰는 웹 화면, 실제 브라우저 시험 보고서 | Python, uv, MCP, SQLite, Flask, Playwright |
| [`12-22_fullstack`](12-22_fullstack) | FastAPI 입문 8단계, 게시판을 백엔드·웹·앱으로 분리하고 HTTP MCP 연결, 결과 보고서 | Python, uv, FastAPI, React, Expo, MCP, SQLite |
| [`12-22_agent`](12-22_agent) | 수강신청 상담 AI 에이전트: 도구 호출, LLM 자동 전환(Gemini → OpenRouter → 개발용 로컬 Claude Code), 개인정보 가리기, 웹 채팅, 골든셋 80문항 채점, 결과 보고서 | Python, uv, FastAPI, SQLite, Gemini, OpenRouter |

**결론:** 실제 브라우저로 회원 6명 시나리오 20개를 돌려 확인 항목 41/41 통과, Claude(MCP)로 쓴 글이 웹에 그대로 보였다. 시험 중 찾은 문제 5건(로그인 잠금 미동작 등)은 고쳤다. 결과 보고서: [웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-22_board/preview.html). 코드는 [board-mcp](https://github.com/jung-seon-woo/board-mcp) 저장소.

**결론 (프론트엔드·백엔드 분리):** 웹(React)·앱(Expo)·AI(MCP)가 FastAPI 백엔드 하나를 함께 쓰며 규칙은 한 곳에만 있다. 새 API 시험 81/81, 기존 MCP 42/42, 브라우저 확인 23/23 통과. 앱은 에뮬레이터에서만 확인했다. 결과 보고서: [웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-22_fullstack/preview.html).

**결론 (수강신청 상담 에이전트):** 골든셋 정답률은 개발용 53/55(96.4%), 검증용 22/25(88.0%)였다. 틀린 5문항은 모두 필요한 안내를 빠뜨린 경우였다. Gemini, OpenRouter, 로컬 Claude Code 모두 실제 응답을 확인했다. 결과 보고서: [웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-22_agent/preview.html). 코드는 [`12-22_agent/code`](12-22_agent/code).

---

## 2026-12-21 작업 정리 (5일차)

| 폴더 | 내용 | 스택 |
|---|---|---|
| [`12-21_chatbot`](12-21_chatbot) | 수강신청 민원 안내 AI 챗봇: 가상 규정·골든셋 80문항 제작, 검색·프롬프트·규정 문서 A/B 테스트, 채점기 검증, 보안 1단계, Streamlit 웹페이지·배포, 결과 보고서 | Python, numpy, Streamlit, Gemini·Claude, HTML |

**결론:** 프롬프트 규칙을 더하는 것보다 규정 문서에 결론(일정 순서 등)을 직접 적는 것이 확실했다. 반복 실행에서 오류 2개가 0/5→5/5로 고쳐졌고, 잘못된 철회 안내는 5/6→0/6으로 사라졌다. 채택 구성은 `full-kb4`. 결과 보고서: [웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-21_chatbot/preview.html). 코드는 [course-registration-chatbot](https://github.com/jung-seon-woo/course-registration-chatbot) 저장소.

---

## 2026-12-18 작업 정리

| 폴더 | 내용 | 스택 |
|---|---|---|
| [`12-18_ab_test`](12-18_ab_test) | 이메일 A/B 테스트: 신규 vs 기존 고객 중 누구에게 보낼까 (세그먼트별 효과, 상호작용 검정, 표본 수·MDE, 보고서) | Python, matplotlib, HTML |

**결론:** 메일은 신규(+0.63%p)·기존(+0.36%p) 고객 모두의 구매 전환율을 높였다. 신규 고객 효과가 0.28%p 더 컸지만 95% 신뢰구간(−0.01 ~ +0.56%p)이 0을 포함해 판단 보류.

---

## 2026-12-16 작업 정리

| 폴더 | 내용 | 스택 |
|---|---|---|
| [`crawling_practice`](crawling_practice) | 크롤링 연습 사이트 + 크롤러 예제 + 차단·우회 실험 | uv, Flask, requests, BeautifulSoup4, Selenium |
| [`course_tracker`](course_tracker) | 수강과목·졸업요건 관리 GUI (대구가톨릭대 AI빅데이터공학과 2020학번 기준) | uv, PySide6, SQLite, pytest |
| [`python_basics`](python_basics) | 파이썬 기초 문법 정리 01~05 + 모듈·패키지·파일 입출력 실습 | Python |
| [`budget_app`](budget_app) | 가계부 데스크톱 앱 + 샘플 데이터 생성기 | Python, SQLite |
| [`ab_test_slides`](ab_test_slides) | 13차시 A/B 테스트 슬라이드 5장: 실험 설계서, 빈칸 양식, 표본 수, 결과 분석(가상·실제 데이터) | 슬라이드 |
| [`hillstrom_ab`](hillstrom_ab) | Hillstrom 이메일 A/B 테스트 실제 데이터 분석 (배정 확인, 신뢰구간, 하위 그룹, 함정) | Python |
| [`materials`](materials) | 강의 자료: 고급과정 3·4일차 AI 데이터분석 (PDF, 33쪽) + 실습 데이터 Hillstrom 이메일 A/B 테스트 (CSV) | PDF, CSV |
| [`budget-web`](budget-web) | 가계부 웹 버전 (Vercel 배포 구성) | React(Vite), Python API, Supabase Postgres |

---

### 1. crawling_practice: 크롤링 연습과 크롤러 차단 실험

**한 일 (순서대로)**
1. Flask 연습 사이트(도서 30권, 뉴스, 랭킹) + bs4 기본 예제 `01`~`05`
2. 어려움 모드(`/hard`) 추가: 헤더 검사, 속도 제한(10초 15회), 허니팟 IP 차단, JS 동적 렌더링, HMAC 서명 토큰 API, HTML 난독화
3. bs4로 정말 안 긁히는지 검증 → `09_verify_blocked.py` **24/24 차단**
4. Selenium 우회 코드 `10_selenium_bypass.py`
5. Selenium 탐지 추가: 헤드리스 UA, JS 챌린지(작업증명 + `webdriver`·`cdc_` 등 지문), 행동 검사(마우스 이동) → `11_verify_selenium_blocked.py` **5/5 차단**
6. Orca 브라우저, OCR(Windows 내장), Claude VLM으로 수집 시도 및 막는 방법 조사
7. 최종 결과 보고서 → [`docs/final_report.html`](crawling_practice/docs/final_report.html)

**결론:** HTML을 꼬는 방어는 bs4·Selenium을 막았지만, 화면을 읽는 방식(좌표 정렬·OCR·VLM)은 막지 못했다.

| 수집 방법 | 결과 | 막힌 지점 / 비고 |
|---|---|---|
| requests + bs4 (헤더 없음) | 0권 | 헤더 검사 |
| requests + bs4 (브라우저 헤더) | 0권 | JS 챌린지 |
| requests 공략 스크립트 `07`·`08` | 30권 | 챌린지 풀이 + 토큰·헤더 위조 + `<style>` 해석 |
| Selenium 헤드리스 기본 | 0권 | 헤드리스 UA |
| Selenium 창 모드·UA 위장·회피 옵션 | 0권 | JS 챌린지 (`webdriver`, `cdc_`) |
| Selenium + `cdc_` 삭제 | 8권 | 행동 검사 |
| Selenium + ActionChains 마우스 흉내 | 뚫림 | 한계 사례 |
| Orca 브라우저 (기본 click) | 8권 | 행동 검사 |
| Orca 브라우저 (mouse move + click) | 30/30권 | 뚫림 |
| Windows 내장 OCR (난독화 페이지) | 가격 10/10 | 제목 7/10, 저자 1/10 |
| Claude VLM (난독화 페이지) | 30/30 항목 | 제목·저자·가격 모두 정확 |

미확인: Firecrawl API(`12_firecrawl_test.py` 준비만, 터널·API 키 필요), Orca computer use(중단).

**실행**
```bash
cd crawling_practice
uv sync
uv run site/app.py                            # http://127.0.0.1:5000
uv run crawler/01_bs4_basics.py               # 기본 예제 01~05
uv run crawler/09_verify_blocked.py           # bs4 차단 검증
uv run crawler/11_verify_selenium_blocked.py  # Selenium 차단 검증
```

---

### 2. course_tracker: 수강과목 관리 프로그램

- 학과 커리큘럼 32과목(`data/curriculum/aibigdata_2020.json`)과 졸업요건(`data/requirements/graduation_2020.json`)을 JSON으로 관리
- 수강 기록은 SQLite에 저장 (`data/user/`, 저장소에는 올리지 않음)
- 학기별 보기, 4.5 만점 평점 계산, 졸업요건 진행률, 요건 편집 화면
- 테스트 12개 (평점·졸업요건 계산)

> 커리큘럼·졸업학점은 학과 홈페이지 기준 임시값(`verified: false`)이라 학사 요람으로 확인 필요.

**실행**
```bash
cd course_tracker
uv sync
uv run course-tracker
uv run pytest
```

---

### 3. python_basics: 파이썬 기초

| 파일 | 내용 |
|---|---|
| `01_자료형_리스트_튜플_셋_딕셔너리.py` | 리스트·튜플·셋·딕셔너리 |
| `02_함수.py` | 함수 정의, 인자, 반환값 |
| `03_모듈_기본_표준모듈.py` | import와 표준 모듈 |
| `04_모듈_직접만들기_패키지.py` | 직접 만든 모듈(`mymath.py`)과 패키지(`mypackage/`) |
| `05_파일_입출력.py` | 텍스트·CSV·JSON·pickle 입출력 (결과 파일은 `file_io_practice/`) |

```bash
cd python_basics
python 01_자료형_리스트_튜플_셋_딕셔너리.py
```

---

### 4. budget_app / budget-web: 가계부

- `budget_app`: 데스크톱 가계부. 수입·지출, 결제수단, 예산, 반복 거래 관리. `app_classic.py`는 이전 버전
- `sample_data.py`: 1인 가구 1년치 가짜 데이터 생성 (DB 파일은 저장소에 올리지 않음)
- `budget-web`: 같은 기능의 웹 버전. 프런트 React(Vite), 백엔드 Python, DB는 Supabase Postgres

```bash
cd budget_app
python sample_data.py   # budget.db 생성
python app.py

cd budget-web
cp .env.example .env    # DATABASE_URL 입력
npm install && npm run dev
```
