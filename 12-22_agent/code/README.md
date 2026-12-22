# AI 에이전트 서비스

LLM이 도구를 골라 쓰며 답하는 에이전트와 웹 채팅 화면입니다.

## 실행

1. `.env.example`을 `.env`로 복사하고 `GEMINI_API_KEY`, `OPENROUTER_API_KEY`를 넣습니다. ([uv](https://docs.astral.sh/uv/) 필요)
2. `uv run uvicorn app.main:app --port 8000`
3. http://127.0.0.1:8000 을 엽니다.

`.env`를 바꾸면 서버를 다시 시작해야 합니다. 테스트는 `uv run pytest`로 돌립니다.

## 용도 (AGENT_MODE)

- `counsel` (기본): 가상의 한국대학교 수강신청 규정으로 답하는 상담 에이전트. 질문은 500자까지이고,
  학번·전화번호·이메일·주민번호는 LLM에 보내거나 저장하기 전에 가립니다. 이름은 가리지 못합니다.
- `general`: 계산, 웹페이지 읽기, 메모를 하는 범용 비서.

규정을 바꾸려면 `knowledge/course_registration.md`를 고치고 서버를 다시 시작합니다. 일정표도 이 파일에서 읽습니다.

채점: `uv run --with numpy python evaluate.py --split dev` ([course-registration-chatbot](https://github.com/jung-seon-woo/course-registration-chatbot)을
옆 폴더에 `chatbot-data`라는 이름으로 받아 두어야 합니다.
Gemini 무료 한도와 Claude 구독 사용량을 씁니다.)

## LLM 폴백

Gemini → OpenRouter → 로컬 Claude Code 순서입니다. 한도 소진(429), 크레딧 소진(402), 키 오류,
서버 장애이거나 키가 비어 있으면 다음으로 넘어갑니다. 대기 시간이 지나면 앞 순서부터 다시 시도합니다.
요청 형식 오류(400)는 버그를 가리지 않도록 폴백하지 않고 그대로 표시합니다.

## Claude Code 릴레이는 임시용

- 기본은 꺼짐입니다. 본인 PC에서 개발할 때만 `.env`에서 `CLAUDE_RELAY=1`로 켭니다.
- 로그인된 `claude -p`를 도구 없이 텍스트 모델로만 부르며, 구독 사용량에서 차감됩니다.
- 이 PC에서 직접 연 화면에서만 작동하고, 24시간 호출 횟수 상한이 있습니다(서버 재시작 시 초기화).
- Anthropic은 구독 로그인으로 다른 사용자의 요청을 처리하는 것을 허용하지 않습니다.
  공개 전에 `CLAUDE_RELAY=0`으로 바꾸고, Claude가 필요하면 Anthropic API 키를 쓰세요.
  https://code.claude.com/docs/en/legal-and-compliance

## 구성

| 파일 | 역할 |
|---|---|
| `app/agent.py` | 에이전트 루프 |
| `app/profiles.py` | 용도별 프롬프트·도구, 개인정보 가리기 |
| `app/schedule.py` | 규정의 일정표를 읽어 현재 진행 상태 계산 |
| `evaluate.py` | 골든셋 채점 |
| `app/providers.py` | LLM 연결, 폴백, 릴레이 |
| `app/tools.py` | 범용 도구: 시각, 계산, 웹페이지 읽기, 메모 저장·검색 |
| `app/store.py` | 대화·메모 저장 (`agent.db`) |
| `app/main.py` | API와 화면 |

로그인 기능이 없으므로 이대로 인터넷에 공개하면 안 됩니다.
