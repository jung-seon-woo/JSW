# board-mcp: 일반 게시판 MCP 서버

📋 **[실제 사용 시험 보고서 (스크린샷 27장, 41/41 통과)](docs/test-report/README.md)**

Claude 같은 AI가 게시판을 읽고 쓸 수 있게 해 주는 MCP 서버. 데이터는 SQLite 파일 하나(`board.db`)에 저장한다.

## 도구 21개

| 구분 | 도구 | 하는 일 |
|---|---|---|
| 계정 | `register`, `login`, `logout`, `whoami` | 가입(첫 가입자는 관리자), 로그인(5번 실패 시 10분 잠금) |
| 읽기 | `list_boards`, `list_posts`, `search_posts`, `get_post` | 로그인 없이 가능. 고정글 맨 위, 페이지 나누기 |
| 글·댓글 | `create_post`, `update_post`, `delete_post`, `like_post`, `add_comment`, `delete_comment`, `report` | 로그인 필요. 수정은 본인만, 삭제는 본인·관리자 |
| 관리자 | `create_board`, `pin_post`, `restore_post`, `list_reports`, `resolve_report`, `ban_user` | 게시판 만들기, 고정글, 삭제 복구, 신고 검토, 이용 정지 |

## 플랫폼 규칙

- **회원**: 아이디 2~20자(한글·영문·숫자·_), 비밀번호 8자 이상. 비밀번호는 scrypt 해시로만 저장
- **게시판**: 공지(관리자만 글쓰기)·자유·질문이 기본. 관리자가 더 만들 수 있음
- **도배 방지**: 10분에 글 5개, 댓글 20개, 1시간에 신고 10건 (관리자는 글·댓글 제한 없음)
- **신고**: 서로 다른 3명이 신고하면 자동 숨김 → 관리자가 숨김 유지(hide) 또는 기각(dismiss)
- **숨김 글**: 관리자와 작성자 본인에게만 보임
- **삭제**: 실제로 지우지 않고 숨김 처리. 관리자가 복구 가능
- **추천**: 한 번 더 누르면 취소. 자기 글은 추천 불가. 자기 글을 읽으면 조회수 안 오름
- **정지 회원**: 읽기만 가능

## 설치 (Claude Code 플러그인)

MCP 서버와 사용 방법 skill이 한 번에 설치된다. 먼저 [uv](https://docs.astral.sh/uv/)가 설치돼 있어야 한다.

```
/plugin install board --marketplace jung-seon-woo/board-mcp
```

Claude Code 2.1.275보다 오래된 버전이면 두 단계로:

```
/plugin marketplace add jung-seon-woo/board-mcp
/plugin install board@board-mcp
```

설치 후 Claude Code를 다시 시작하고 "게시판에 가입해줘"라고 말하면 된다. 처음 가입한 사람이 관리자가 된다.

- 데이터는 `~/.board-mcp/board.db`에 저장된다 (플러그인을 업데이트·삭제해도 남음). 환경변수 `BOARD_DB`로 바꿀 수 있다
- 로그인 상태는 Claude Code 세션마다 따로다

## 프론트엔드와 백엔드

```
웹 (frontend/, React)  ─┐
앱 (mobile/, Expo)     ─┼─ REST /api/v1 ─┐
AI (Claude 등)         ─── MCP  /mcp ────┴─▶ 백엔드 (FastAPI) ─▶ service.py ─▶ SQLite
```

규칙(권한, 도배 방지, 자동 숨김)은 `service.py` 한 곳에만 있어서 웹·앱·AI가 똑같이 동작한다.

### 1. 백엔드 + 웹

```bash
cd frontend && npm install && npm run build && cd ..
uv run board-api          # http://127.0.0.1:8100   API 문서: /docs
```

웹 화면을 고치면서 볼 때는 `board-api`를 켜 둔 채 다른 터미널에서 `cd frontend && npm run dev` → http://127.0.0.1:5173 (저장하면 바로 반영).

### 2. 앱 (안드로이드 에뮬레이터)

`board-api`와 에뮬레이터를 켜 둔 채로:

```bash
cd mobile && npm install && npm run android
```

- Expo Go가 없으면 자동으로 설치된다. 안드로이드 17부터는 처음에 "근처 기기" 권한을 묻는데, 내 컴퓨터의 백엔드에 접속하는 데 필요하니 허용한다
- 오르카에서는 `orca emulator attach emulator-5554`로 화면을 붙이고 `tap`·`type`·`ax`로 조작할 수 있다
- 실제 휴대폰: 컴퓨터 주소가 192.168.0.10이면 백엔드는 `BOARD_API_HOST=0.0.0.0 BOARD_ALLOWED_HOSTS=192.168.0.10`, 앱은 `EXPO_PUBLIC_API_URL=http://192.168.0.10:8100`으로 켜고 `npx expo start --go`의 QR을 찍는다. 같은 와이파이의 누구나 접속할 수 있고 암호화되지 않으므로 믿을 수 있는 곳에서만 쓴다 (이 방법은 아직 시험하지 않았다)
- 앱에는 관리 화면과 영상 재생이 없다. 웹에서 한다

### 3. AI 연결 (MCP)

| | stdio (플러그인) | HTTP |
|---|---|---|
| 주소 | Claude Code가 `board-mcp`를 직접 실행 | `http://127.0.0.1:8100/mcp` |
| 로그인 | `login` 도구 (비밀번호가 대화에 남음) | 토큰 (비밀번호 필요 없음) |
| 도구 | 21개 | 18개 (`register`·`login`·`logout` 제외) |

HTTP 방식: 웹에서 로그인 → **MCP 연결** → 토큰 만들기 → 나온 `claude mcp add ...` 명령을 터미널에서 실행 → Claude Code 새로 시작. 토큰은 90일 동안 쓸 수 있고 같은 화면에서 바로 끊을 수 있다.

### API 설계

| 주소 | 메서드 | 하는 일 |
|---|---|---|
| `/auth/register` `/auth/login` `/auth/logout` `/auth/me` | POST, GET | 가입, 로그인, 로그아웃, 내 정보 |
| `/auth/mcp-tokens` `/auth/mcp-tokens/{id}` | GET, POST, DELETE | MCP 토큰 |
| `/boards` | GET, POST | 게시판 목록, 만들기(관리자) |
| `/posts?board=&q=&page=&page_size=` | GET, POST | 목록·검색, 글쓰기 |
| `/posts/{id}` | GET, PATCH, DELETE | 읽기, 고치기, 지우기 |
| `/posts/{id}/views` `/posts/{id}/comments` | POST | 조회수, 댓글 쓰기 |
| `/posts/{id}/like` `/posts/{id}/pin` `/users/{이름}/ban` | PUT, DELETE | 켜기, 끄기 |
| `/posts/{id}/restore` | POST | 지운 글 되살리기(관리자) |
| `/comments/{id}` | DELETE | 댓글 지우기 |
| `/reports` `/reports/resolve` | GET, POST | 신고, 목록·처리(관리자) |

모두 `/api/v1`로 시작한다. 오류는 `{"detail": "한국어 안내"}`와 상태 코드로 온다: 400 입력 오류, 401 로그인 필요, 403 권한 없음, 404 없음, 409 중복, 422 형식 오류, 429 횟수 제한.

로그인 상태: 웹은 자바스크립트가 읽을 수 없는 HttpOnly 쿠키, 앱은 휴대폰 보안 저장소의 토큰을 쓴다. DB에는 토큰의 해시만 저장한다.

## 이전 웹 화면 (Flask)

React 웹으로 옮기기 전 화면이다. 같은 데이터를 쓰므로 함께 켜도 된다. `board-record` 녹화는 기본으로 이 화면(5000번)을 찍는다.

브라우저로 쓰는 게시판 화면. MCP 서버와 같은 데이터(`~/.board-mcp/board.db`)를 쓰므로 Claude Code에서 쓴 글이 웹에 보이고, 웹에서 쓴 글을 Claude가 읽는다.

```bash
git clone https://github.com/jung-seon-woo/board-mcp
cd board-mcp
uv run board-web          # http://127.0.0.1:5000
```

- 목록(게시판 탭, 검색, 고정글, 페이지), 글 읽기·쓰기·수정·삭제, 댓글, 추천, 신고
- 관리 화면(`/admin`): 신고 검토, 게시판 만들기, 이용 정지, 삭제 글 복구
- 맨 위 **🤖 에이전트용 프롬프트 복사** 버튼: Claude Code 같은 에이전트에 붙여 넣을 안내문(llms.txt 읽기, 화면 녹화·직접 조작 안내 포함)을 복사한다. `/llms.txt`, `/agent-prompt.txt`로도 열린다
- 화면 녹화: `uv run board-record`로 웹 화면을 녹화(.webm, `~/.board-mcp/recordings`)하면 `/media/<파일>`로 재생된다. 글 내용에 그 주소를 넣으면 글 화면에 영상 플레이어가 붙는다. `--post 번호`, `--manual`(직접 조작, 창을 닫으면 저장), `--headed`
- 보안: 폼마다 CSRF 토큰, 입력 내용 자동 이스케이프(스크립트 실행 안 됨), 세션 쿠키 HttpOnly
- 내 컴퓨터용(127.0.0.1). 인터넷에 공개하려면 HTTPS와 운영용 서버(gunicorn 등)가 필요하다

## 개발용 실행

```bash
uv sync
uv run board-mcp                                   # 서버만 실행 (stdio)
claude --plugin-dir .                              # 이 폴더를 플러그인으로 불러 시험
```

## 사용 방법 skill

`skills/board/SKILL.md`: Claude에게 게시판 쓰는 법을 알려주는 설명서. 로그인 확인 순서, 글 번호 찾는 법, 삭제·정지 전 확인, 관리자 업무, 오류별 대처, 비밀번호·게시글 속 지시 다루기.

플러그인으로 설치하면 함께 설치된다.

## 시험

```bash
uv run python tests/test_mcp.py    # MCP 서버를 실제로 띄워 42가지 확인. 임시 DB 사용
uv run python tests/test_api.py    # REST API와 HTTP MCP 81가지 확인. 임시 DB 사용
uv run python tests/test_web.py    # 이전 웹 화면(Flask) 확인
uv run python tests/e2e_report.py  # 실제 브라우저로 시나리오 20개 + 스크린샷 → docs/test-report/
```

## 구조

- `src/board_mcp/service.py`: 게시판 로직과 SQLite. 웹 화면을 붙여도 이 함수들을 그대로 쓴다
- `src/board_mcp/server.py`: MCP 도구 등록 (stdio·HTTP 공용)
- `src/board_mcp/api/`: 백엔드 (FastAPI). `routes.py` 주소, `schemas.py` 모양, `auth.py`·`tokens.py` 로그인, `mcp_http.py` HTTP MCP
- `frontend/`: 웹 (React + Vite). `mobile/`: 앱 (React Native + Expo)
- `src/board_mcp/web/`: 이전 웹 화면 (Flask + 템플릿)
- `src/board_mcp/record.py`: `board-record` 화면 녹화 (Playwright)
- `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.mcp.json`: 플러그인 설정 (이 저장소가 곧 마켓플레이스)
- `llms.txt`: AI가 이 프로젝트를 빠르게 파악하도록 정리한 요약 ([llmstxt.org](https://llmstxt.org) 형식)

## 아직 없는 것

- 내 컴퓨터용이다. 인터넷에 공개하려면 HTTPS, `BOARD_COOKIE_SECURE=1`, `BOARD_ALLOWED_HOSTS` 설정과 가입 횟수 제한이 필요하다
- stdio MCP는 비밀번호를 대화창에 입력하므로 대화 기록에 남는다. HTTP MCP(토큰)를 쓰면 해결된다
- 비밀번호 변경·탈퇴, 첨부 파일, 알림, 쪽지
