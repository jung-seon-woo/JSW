# 12/22 작업 (6일차): 회원제 게시판 (MCP 서버 + skill + 웹 화면) 과 실제 사용 시험

**질문:** 일반 게시판을 Claude가 쓸 수 있는 MCP 버전으로 만들고, 사용 방법 skill과 함께 플러그인으로 배포할 수 있을까? 실제로 써도 문제가 없을까?

## 결과: 실제 브라우저 시험 41/41 통과, 시험 중 찾은 문제 5건 고침

**[결과 보고서 웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-22_board/preview.html)**

| 만든 것 | 내용 |
|---|---|
| MCP 서버 | 도구 21개: 가입·로그인, 글·댓글·추천·신고, 관리자(게시판 만들기, 고정, 신고 검토, 이용 정지, 복구). SQLite |
| 플랫폼 기능 | 첫 가입자 관리자, 비밀번호 scrypt 해시, 로그인 5회 실패 잠금, 도배 방지(10분에 글 5개), 신고 3건 자동 숨김 |
| 사용 방법 skill | 로그인 확인 순서, 글 번호 찾기, 삭제·정지 전 확인, 오류별 대처, 게시글 속 지시 무시 |
| 플러그인 배포 | MCP 서버 + skill을 한 번에 설치: `/plugin install board --marketplace jung-seon-woo/board-mcp` |
| 웹 화면 | Flask. MCP와 같은 DB를 써서 Claude가 쓴 글이 웹에 보임. CSRF 토큰, XSS 이스케이프 |

| 시험 | 결과 |
|---|---|
| 실제 브라우저(Playwright) 시나리오 20개, 회원 6명 | 41/41 |
| MCP 서버 자동 시험 | 42/42 |
| 웹 화면 자동 시험 | 21/21 |

**시험에서 찾아 고친 문제:** 로그인 잠금이 동작하지 않음(실패 기록 롤백), 댓글 뒤 목록으로 튕김, 페이지 위 여백 없음, 오류 화면에서 로그인 상태 안 보임, 시험 서버가 안 꺼짐(시험 도구)

## 파일

| 파일 | 내용 |
|---|---|
| [`preview.html`](preview.html) | 결과 보고서. **[웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-22_board/preview.html)** |
| [`img/`](img) | 시험 스크린샷 27장 |
| [`code/`](code) | 게시판 전체 코드 (플러그인 구조 그대로). 아래 표 참고 |

### code/ 구성

| 경로 | 내용 |
|---|---|
| `src/board_mcp/service.py` | 게시판 핵심 로직과 SQLite (회원, 권한, 도배 방지, 신고) |
| `src/board_mcp/server.py` | MCP 서버: 도구 21개 |
| `src/board_mcp/web/` | 웹 화면 (Flask + 템플릿) |
| `skills/board/SKILL.md` | 사용 방법 skill |
| `.claude-plugin/`, `.mcp.json` | 플러그인·마켓플레이스 설정 |
| `tests/` | MCP 시험(42), 웹 시험(21), 실제 브라우저 시험·보고서 생성 |

실행: `cd code && uv run board-web` (웹, http://127.0.0.1:5000) · `uv run python tests/test_mcp.py` (시험)

플러그인 설치·최신 코드: [board-mcp](https://github.com/jung-seon-woo/board-mcp) 저장소 ([시험 보고서](https://github.com/jung-seon-woo/board-mcp/blob/master/docs/test-report/README.md))

**스택:** Python, uv, MCP Python SDK, SQLite, Flask, Playwright, Claude Code 플러그인
