# =====================================================================
# STEP 8. 프로젝트 구조 - 지금까지 배운 것 합치기
# =====================================================================
# 실행:    uv run fastapi dev step08_project/main.py
# 테스트:  uv run pytest -v
#
# 새 기능은 "내 할 일은 나만 볼 수 있다" 하나뿐이다. 나머지는 STEP 5~7 의 코드를
# 역할별로 파일을 나눠 정리한 것이다. 이 순서로 읽으면 이해하기 쉽다.
#
#   config.py          설정값 (.env 읽기)
#   database.py        엔진, 세션                      ← STEP 6
#   models.py          테이블과 요청/응답 모델          ← STEP 3, 6
#   security.py        해시, 토큰, 로그인 확인          ← STEP 7
#   routers/users.py   회원가입, 로그인                ← STEP 7
#   routers/todos.py   할 일 CRUD                     ← STEP 4, 6
#   main.py            위의 조각들을 조립 (지금 이 파일)
#
# 요청이 처리되는 길:
#   요청 → main → router → 의존성(로그인 확인, 세션) → 엔드포인트 → DB → 응답
# =====================================================================

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import create_tables      # 앞의 점(.) = "나와 같은 패키지 안에서"
from .routers import todos, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="STEP 8 - Todo 서비스", lifespan=lifespan)

# 각 파일에 나눠 만든 라우터를 본체에 붙인다
app.include_router(users.router)
app.include_router(todos.router)


# 서버가 살아 있는지 확인하는 용도. 배포 환경에서 자주 쓴다.
@app.get("/health", tags=["기타"])
def health():
    return {"status": "ok"}
