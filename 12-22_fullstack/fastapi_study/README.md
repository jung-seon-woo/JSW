# FastAPI 백엔드 입문 (uv)

할 일(Todo) API 하나를 8단계에 걸쳐 키워 가며 백엔드의 기본 개념을 배웁니다.
설명은 각 파일의 주석에 있고, 파일 끝마다 "직접 해보기"가 있습니다.

## 시작하기

터미널에서 이 폴더로 이동한 뒤 실행합니다.

```powershell
cd fastapi_study
uv sync
uv run fastapi dev step01_hello.py
```

브라우저에서 <http://127.0.0.1:8000/docs> 를 열면 API를 눌러서 테스트할 수 있습니다.
서버는 `Ctrl + C`로 끄고, 다음 단계는 파일 이름만 바꿔 실행합니다.

## 학습 순서

| 단계 | 파일 | 배우는 것 | 이전 단계에서 부족했던 점 |
|---|---|---|---|
| 1 | `step01_hello.py` | 서버, 요청과 응답, 엔드포인트 | |
| 2 | `step02_params.py` | 경로·쿼리 매개변수, 타입 검사 | 항상 같은 응답만 준다 |
| 3 | `step03_body.py` | POST, 요청 본문, Pydantic 모델 | 데이터를 보낼 수 없다 |
| 4 | `step04_crud.py` | CRUD, 상태 코드, 에러 처리 | 수정·삭제와 에러 응답이 없다 |
| 5 | `step05_depends.py` | 의존성 주입(`Depends`), `yield` | 같은 준비 코드가 반복된다 |
| 6 | `step06_database.py` | SQLite, SQLModel, 세션 | 서버를 끄면 데이터가 사라진다 |
| 7 | `step07_auth.py` | 비밀번호 해시, JWT, 로그인 | 누가 요청했는지 모른다 |
| 8 | `step08_project/` | 파일 분리, 라우터, 설정, 테스트 | 한 파일이 너무 길어진다 |

각 단계는 **파일 읽기 → 실행 → `/docs`에서 눌러보기 → 직접 해보기** 순서로 진행하세요.
가장 어려운 곳은 5단계입니다. 6~8단계가 모두 여기에 기대고 있으니 충분히 익히고 넘어가세요.

8단계 실행과 테스트:

```powershell
uv run fastapi dev step08_project/main.py
uv run pytest -v
```

## uv 사용법

uv는 파이썬 패키지와 가상환경을 관리하는 도구입니다. `pip`와 `venv`의 역할을 함께 합니다.

| 명령 | 하는 일 |
|---|---|
| `uv init` | 새 프로젝트 만들기 |
| `uv add 패키지` | 패키지 설치 + `pyproject.toml`에 기록 |
| `uv add --dev 패키지` | 개발할 때만 쓰는 패키지 추가 (예: pytest) |
| `uv remove 패키지` | 패키지 제거 |
| `uv sync` | 기록된 그대로 환경 맞추기 (다른 PC에서 받았을 때) |
| `uv run 명령` | 가상환경 안에서 실행 (activate가 필요 없음) |

- `pyproject.toml`: 이 프로젝트에 필요한 패키지 목록
- `uv.lock`: 실제 설치된 정확한 버전 기록. 직접 수정하지 않습니다.
- `.venv/`: 패키지가 설치된 가상환경. 지워도 `uv sync`로 복구됩니다.

이 프로젝트는 다음 명령으로 만들었습니다.

```powershell
uv init --bare --name fastapi-study --python 3.13
uv add "fastapi[standard]" sqlmodel pyjwt "pwdlib[argon2]"
uv add --dev pytest
```

## 자주 만나는 문제

| 증상 | 원인과 해결 |
|---|---|
| 포트 8000이 이미 사용 중 | 이전 서버를 `Ctrl + C`로 끄거나 `--port 8001`을 붙여 실행 |
| 422 응답 | 보낸 값이 모델과 다름. 응답의 `loc`(위치)와 `msg`(이유) 확인 |
| 500 응답 | 서버 코드 오류. 브라우저가 아니라 **터미널**의 에러 메시지 확인 |
| `no such column` | 모델을 바꿨는데 DB는 옛날 구조. 연습용 `.db` 파일을 지우고 재시작 |
| 코드를 저장하면 로그인이 풀림 | 비밀키가 재시작마다 바뀜. 8단계는 `.env.example`을 `.env`로 복사하고 키를 넣으면 유지 |

## `def`와 `async def`

이 자료의 엔드포인트는 모두 `def`입니다. FastAPI가 별도 스레드에서 실행해 주므로 그대로 써도 됩니다.
`async def`는 안에서 `await`를 쓰는 비동기 라이브러리를 사용할 때 씁니다.
`async def` 안에서 오래 걸리는 일반 코드를 실행하면 서버 전체가 멈추니, 헷갈리면 `def`를 쓰세요.

## 다 끝냈다면

1. 8단계에 마감일(`due_date`)이나 카테고리 기능을 추가하고 테스트도 작성하기
2. Alembic으로 데이터를 지우지 않고 테이블 구조 바꾸기
3. SQLite를 PostgreSQL로 바꾸기
4. Docker로 배포하기
