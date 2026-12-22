# board-mcp: 일반 게시판 MCP 서버

📋 **[실제 사용 시험 보고서 (스크린샷 27장, 41/41 통과)](https://github.com/jung-seon-woo/board-mcp/blob/master/docs/test-report/README.md)**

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

## 웹 화면

브라우저로 쓰는 게시판 화면. MCP 서버와 같은 데이터(`~/.board-mcp/board.db`)를 쓰므로 Claude Code에서 쓴 글이 웹에 보이고, 웹에서 쓴 글을 Claude가 읽는다.

```bash
git clone https://github.com/jung-seon-woo/board-mcp
cd board-mcp
uv run board-web          # http://127.0.0.1:5000
```

- 목록(게시판 탭, 검색, 고정글, 페이지), 글 읽기·쓰기·수정·삭제, 댓글, 추천, 신고
- 관리 화면(`/admin`): 신고 검토, 게시판 만들기, 이용 정지, 삭제 글 복구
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
uv run python tests/test_web.py    # 웹 화면 21가지 확인
uv run python tests/e2e_report.py  # 실제 브라우저로 시나리오 20개 + 스크린샷 → docs/test-report/
```

## 구조

- `src/board_mcp/service.py`: 게시판 로직과 SQLite. 웹 화면을 붙여도 이 함수들을 그대로 쓴다
- `src/board_mcp/server.py`: MCP 도구 등록
- `src/board_mcp/web/`: 웹 화면 (Flask + 템플릿)
- `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.mcp.json`: 플러그인 설정 (이 저장소가 곧 마켓플레이스)
- `llms.txt`: AI가 이 프로젝트를 빠르게 파악하도록 정리한 요약 ([llmstxt.org](https://llmstxt.org) 형식)

## 아직 없는 것

- 내 컴퓨터에서만 쓴다 (stdio). 여러 사람이 접속하려면 HTTP 방식 + 연결별 인증(OAuth 등)이 필요하다
- 비밀번호를 대화창에 입력하므로 대화 기록에 남는다. 실서비스라면 브라우저 로그인 방식으로 바꿔야 한다
- 비밀번호 변경·탈퇴, 첨부 파일, 알림, 쪽지
