# =====================================================================
# STEP 5. 의존성 주입 - Depends
# =====================================================================
# 실행:  uv run fastapi dev step05_depends.py
#
# 문제: 여러 엔드포인트에 똑같은 준비 작업이 반복된다.
#       (번호로 찾기, 로그인 확인, DB 연결 ...)
# 해결: 준비 작업을 함수로 만들고 "이 함수의 결과가 필요해요"라고 적어 두면
#       FastAPI 가 대신 실행해서 결과를 넣어준다. → 의존성 주입
#
# 식당 비유: 요리사(엔드포인트)가 재료를 사러 가지 않는다.
#           필요한 재료를 적어 두면 누군가(FastAPI) 손질해서 가져다준다.
#
# STEP 6(DB)과 STEP 7(로그인)이 모두 이 기능 위에서 돌아가므로 꼭 이해하고 가자.
# =====================================================================

from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query

app = FastAPI(title="STEP 5 - 의존성 주입")

todos = {i: {"id": i, "title": f"할 일 {i}"} for i in range(1, 31)}


# ---------------------------------------------------------------------
# 1. 기본형 - 공통 매개변수 묶기
# ---------------------------------------------------------------------
# 의존성 함수도 엔드포인트처럼 쿼리/경로 매개변수를 받을 수 있다.
def get_page(
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> dict:
    return {"offset": offset, "limit": limit}


# Annotated[결과 타입, Depends(함수)]
#   "page 자리에는 get_page 를 실행한 결과를 넣어줘"
#   주의: get_page() 가 아니라 get_page! (실행은 FastAPI 가 한다)
@app.get("/todos")
def list_todos(page: Annotated[dict, Depends(get_page)]):
    start = page["offset"]
    return list(todos.values())[start : start + page["limit"]]


# ---------------------------------------------------------------------
# 2. 찾기 + 404 처리를 의존성으로
# ---------------------------------------------------------------------
def get_todo_or_404(todo_id: int) -> dict:
    if todo_id not in todos:
        raise HTTPException(status_code=404, detail="할 일을 찾을 수 없습니다")
    return todos[todo_id]


# 자주 쓰는 조합은 이름을 붙여 재사용한다
CurrentTodo = Annotated[dict, Depends(get_todo_or_404)]


@app.get("/todos/{todo_id}")
def get_todo(todo: CurrentTodo):
    return todo                       # 여기 도착했다면 todo 는 반드시 존재한다


@app.get("/todos/{todo_id}/title")
def get_todo_title(todo: CurrentTodo):
    return {"title": todo["title"]}


# ---------------------------------------------------------------------
# 3. 문지기 역할 - 통과 못 하면 엔드포인트가 아예 실행되지 않는다
# ---------------------------------------------------------------------
# Header() → 요청 헤더에서 읽는다. x_key 는 X-Key 라는 헤더 이름이 된다.
# 헤더 = 본문과 별도로 붙는 부가 정보 (편지 봉투에 적힌 내용 같은 것)
def check_key(x_key: Annotated[str, Header()]) -> None:
    if x_key != "study":
        raise HTTPException(status_code=403, detail="열쇠가 틀렸습니다")


# 결과값이 필요 없으면 dependencies=[...] 에 적는다
@app.get("/secret", dependencies=[Depends(check_key)])
def get_secret():
    return {"message": "비밀 페이지입니다"}


# ---------------------------------------------------------------------
# 4. yield - 빌려주고, 다 쓰면 정리하기
# ---------------------------------------------------------------------
# return 대신 yield 를 쓰면 엔드포인트가 끝난 뒤 정리 코드가 실행된다.
# with open(...) 이 파일을 자동으로 닫아주는 것과 같은 원리. DB 연결에 사용한다.
def get_resource():
    print("1) 자원 준비")
    try:
        yield "빌린 자원"
    finally:
        print("3) 자원 정리")          # 중간에 에러가 나도 반드시 실행된다


@app.get("/resource")
def use_resource(resource: Annotated[str, Depends(get_resource)]):
    print("2) 엔드포인트 실행")
    return {"resource": resource}


# ---------------------------------------------------------------------
# 직접 해보기
#   1) /resource 를 호출하고 터미널에 찍히는 1) 2) 3) 순서 확인하기
#   2) CurrentTodo 를 사용해 DELETE /todos/{todo_id} 만들기
# ---------------------------------------------------------------------
