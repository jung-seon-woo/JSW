# 12/22 작업 (6일차): FastAPI 입문과 게시판 프론트엔드·백엔드 분리

**질문:** 한 덩어리였던 게시판(Flask)을 백엔드·웹·앱으로 나누고, 웹·앱·AI가 같은 규칙과 데이터를 쓰게 할 수 있을까?

## 결과: 웹(React)·앱(Expo)·AI(MCP)가 백엔드(FastAPI) 하나를 함께 쓴다

**[결과 보고서 웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-22_fullstack/preview.html)**

```
웹 (React)     ─┐
앱 (Expo)      ─┼─ REST /api/v1 ─┐
AI (Claude)    ─── MCP  /mcp ────┴─▶ 백엔드 (FastAPI) ─▶ service.py ─▶ SQLite
```

| 만든 것 | 내용 |
|---|---|
| FastAPI 입문 자료 | 할 일(Todo) API를 8단계로 키우며 배우는 예제와 설명. uv 사용 |
| 백엔드 | FastAPI. 기존 게시판 규칙(`service.py`) 위에 REST API와 HTTP MCP를 얹음 |
| 웹 | React + Vite. 목록·검색·글·댓글·추천·신고·관리, MCP 연결 화면 |
| 앱 | React Native(Expo). 오르카 에뮬레이터(안드로이드 17)에서 만들고 조작해 확인 |
| MCP | 토큰으로 연결하는 HTTP 방식(도구 18개) 추가. 기존 플러그인 방식(21개)도 유지 |

| 시험 | 결과 |
|---|---|
| REST API + HTTP MCP 자동 시험 | 81/81 |
| 기존 MCP 자동 시험 | 42/42 |
| 이전 웹 화면(Flask) 자동 시험 | 27/27 |
| React 웹 실제 브라우저 확인 | 23/23 |
| FastAPI 입문 8단계 pytest | 7/7 |
| 앱 (에뮬레이터에서 조작) | 로그인·유지, 글쓰기·수정, 댓글, 검색, 추천·취소, 신고, 권한 거부·허용 확인 |
| 실제 Claude Code로 HTTP MCP 연결 | 내 계정으로 인식, 게시판 목록 조회 확인 |

**확인하지 못한 것:** 앱의 가입·글/댓글 삭제·로그아웃, 실제 휴대폰, iOS, 설치 파일(APK) 빌드. 인터넷 배포는 하지 않았고 내 컴퓨터에서만 실행한다.

## 파일

| 폴더 | 내용 |
|---|---|
| [`preview.html`](preview.html) | 결과 보고서. **[웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-22_fullstack/preview.html)** |
| [`fastapi_study/`](fastapi_study) | FastAPI 입문 8단계 |
| [`board/src/board_mcp/api/`](board/src/board_mcp/api) | 백엔드: 주소(`routes.py`), 로그인(`auth.py`, `tokens.py`), HTTP MCP(`mcp_http.py`) |
| [`board/frontend/`](board/frontend) | 웹 (React) |
| [`board/mobile/`](board/mobile) | 앱 (Expo) |
| [`board/tests/`](board/tests) | 자동 시험 |
| [`img/`](img) | 화면 캡처 8장 (시험용 임시 데이터) |

API 주소표와 자세한 설명은 [`board/README.md`](board/README.md)에 있다. 같은 날 앞서 만든 게시판(MCP·Flask)은 [`12-22_board`](../12-22_board)에 있다.

## 실행

```bash
# FastAPI 입문
cd fastapi_study
uv sync
uv run fastapi dev step01_hello.py    # http://127.0.0.1:8000/docs

# 게시판 백엔드 + 웹
cd board/frontend && npm install && npm run build && cd ..
uv run board-api                      # http://127.0.0.1:8100

# 앱 (안드로이드 에뮬레이터를 켠 상태에서, 다른 터미널)
cd board/mobile && npm install && npm run android
```

**스택:** Python, uv, FastAPI, SQLite, MCP Python SDK, React, Vite, React Native(Expo), Orca 에뮬레이터
