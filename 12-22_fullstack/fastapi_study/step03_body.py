# =====================================================================
# STEP 3. 데이터 보내기 - 요청 본문(body)과 Pydantic 모델
# =====================================================================
# 실행:  uv run fastapi dev step03_body.py
# 확인:  브라우저 주소창은 GET 만 보낼 수 있다. POST 는 /docs 에서 테스트하자.
#        /docs → POST /todos → [Try it out] → 내용 수정 → [Execute]
#
# HTTP 메서드 = 요청의 "동사"
#   GET    조회      POST   새로 만들기
#   PATCH  일부 수정  DELETE 삭제       (PUT = 전체를 통째로 교체)
#
# 새로 만들 때는 보낼 데이터가 많으므로 주소가 아니라 본문(body)에 JSON 으로 담는다.
# =====================================================================

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="STEP 3 - 요청 본문")


# ---------------------------------------------------------------------
# 1. Pydantic 모델 = 데이터의 "설계도"
# ---------------------------------------------------------------------
# BaseModel 을 상속한 클래스에 "이름: 타입" 을 적으면
#   - 들어온 JSON 을 검사하고
#   - 통과하면 파이썬 객체로 만들어 준다 (todo.title 처럼 점으로 접근)
# 직접 if 문으로 "title 이 있나? 문자열인가? 비었나?" 검사할 필요가 없다.
class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100)   # 기본값 없음 → 필수
    done: bool = False                                 # 기본값 있음 → 생략 가능


# 응답용 설계도. id 는 서버가 정하므로 요청용(TodoCreate)에는 없고 여기에만 있다.
class TodoRead(BaseModel):
    id: int
    title: str
    done: bool


todos: list[TodoRead] = []


# ---------------------------------------------------------------------
# 2. 본문 받기 - 인자의 타입이 Pydantic 모델이면 자동으로 body 에서 읽는다
# ---------------------------------------------------------------------
# "-> TodoRead" (반환 타입)도 FastAPI 가 사용한다.
#   - /docs 에 응답 모양이 표시되고
#   - 설계도에 없는 필드는 응답에서 빠진다 (비밀번호 유출 방지에 유용! STEP 7)
@app.post("/todos")
def create_todo(todo: TodoCreate) -> TodoRead:
    new_todo = TodoRead(id=len(todos) + 1, title=todo.title, done=todo.done)
    todos.append(new_todo)
    return new_todo


@app.get("/todos")
def list_todos() -> list[TodoRead]:
    return todos


# ---------------------------------------------------------------------
# 정리: FastAPI 가 인자를 어디서 읽을지 정하는 규칙
#   주소에 {이름} 이 있다        → 경로 매개변수
#   int, str, bool 같은 단순 타입 → 쿼리 매개변수
#   Pydantic 모델                → 요청 본문(body)
#
# 직접 해보기
#   1) title 을 빼거나 "" 로 보내서 422 응답 확인하기
#   2) TodoCreate 와 TodoRead 에 priority: int (1~5, 기본값 3) 추가하기
#      힌트: Field(default=3, ge=1, le=5)
#   3) 할 일을 만든 뒤 서버를 껐다 켜고 목록 보기 → 사라진다! (해결은 STEP 6)
# ---------------------------------------------------------------------
