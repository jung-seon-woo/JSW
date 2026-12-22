# =====================================================================
# STEP 2. 주소로 값 전달하기 - 경로 매개변수 / 쿼리 매개변수
# =====================================================================
# 실행:  uv run fastapi dev step02_params.py
#
#   http://127.0.0.1:8000/todos/3        ← 3 이 경로(path) 매개변수
#   http://127.0.0.1:8000/todos?done=true&limit=2
#                               └────────┬────────┘
#                                 쿼리(query) 매개변수 (? 뒤에 이름=값, & 로 연결)
#
# 언제 무엇을 쓰나?
#   경로 = "어떤 것"인지 콕 집을 때      (3번 할 일)
#   쿼리 = 목록을 거르거나 개수를 정할 때 (완료된 것만, 2개만)
# =====================================================================

from typing import Annotated

from fastapi import FastAPI, Query

app = FastAPI(title="STEP 2 - 매개변수")

# 아직 데이터베이스를 안 배웠으니 리스트를 임시 저장소로 쓴다
todos = [
    {"id": 1, "title": "파이썬 복습", "done": True},
    {"id": 2, "title": "FastAPI 공부", "done": False},
    {"id": 3, "title": "운동하기", "done": False},
]


# ---------------------------------------------------------------------
# 1. 경로 매개변수 - 주소의 {이름} 이 함수의 같은 이름 인자로 들어온다
# ---------------------------------------------------------------------
# 주소는 원래 전부 문자열이다. 하지만 todo_id: int 라고 타입을 적으면
#   - "3"   → 3 으로 자동 변환
#   - "abc" → 함수 실행 전에 422 에러로 자동 거절
# 일반 파이썬에서 타입 힌트는 "메모"일 뿐이지만, FastAPI 는 실제 검사에 사용한다.
@app.get("/todos/{todo_id}")
def get_todo(todo_id: int):
    for todo in todos:
        if todo["id"] == todo_id:
            return todo
    return {"message": "없는 할 일입니다"}   # 제대로 된 에러 처리는 STEP 4 에서


# ---------------------------------------------------------------------
# 2. 쿼리 매개변수 - 주소에 {이름} 이 없는 인자는 자동으로 쿼리가 된다
# ---------------------------------------------------------------------
# 기본값이 있으면 생략 가능, 기본값이 없으면 필수
#   done: bool | None = None   → true/false 또는 안 보냄(None)
#
# Annotated[타입, 추가조건] 은 타입에 조건을 덧붙이는 문법이다.
#   ge = greater or equal (이상),  le = less or equal (이하)
@app.get("/todos")
def list_todos(
    done: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
):
    result = todos
    if done is not None:
        result = [todo for todo in result if todo["done"] == done]
    return result[:limit]


# ---------------------------------------------------------------------
# 직접 해보기
#   1) /todos/abc 와 /todos?limit=0 에 접속해 422 응답의 내용 읽어보기
#      (어디가(loc) 왜(msg) 틀렸는지 알려준다)
#   2) keyword 쿼리를 추가해서 제목에 그 글자가 들어간 할 일만 돌려주기
#      힌트: if keyword in todo["title"]
# ---------------------------------------------------------------------
