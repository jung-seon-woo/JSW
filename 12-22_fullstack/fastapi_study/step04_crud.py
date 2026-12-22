# =====================================================================
# STEP 4. CRUD 완성 + 상태 코드와 에러 처리
# =====================================================================
# 실행:  uv run fastapi dev step04_crud.py
#
# CRUD = 대부분의 백엔드가 하는 4가지 일
#   Create(생성) POST   /todos        Read(조회)   GET    /todos, /todos/{id}
#   Update(수정) PATCH  /todos/{id}   Delete(삭제) DELETE /todos/{id}
#   → 주소는 "무엇"(명사), 메서드는 "어떻게"(동사). 이런 설계 방식을 REST 라고 한다.
#
# 상태 코드 = 결과를 알려주는 숫자
#   200 성공      201 생성됨         204 성공(돌려줄 내용 없음)
#   401 로그인 필요  403 권한 없음    404 없음    409 충돌(중복)   422 입력값 오류
#   500 서버 코드에서 처리 못 한 오류
#   → 4xx 는 요청한 쪽 잘못, 5xx 는 서버 쪽 잘못
# =====================================================================

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

app = FastAPI(title="STEP 4 - CRUD")


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


# 수정용: 바꾸고 싶은 것만 보내면 되므로 전부 생략 가능(None)
class TodoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    done: bool | None = None


class TodoRead(BaseModel):
    id: int
    title: str
    done: bool


# {번호: 할일} 딕셔너리로 저장하면 번호로 바로 찾을 수 있다
todos: dict[int, TodoRead] = {}
next_id = 1


def find_todo(todo_id: int) -> TodoRead:
    """번호로 할 일을 찾고, 없으면 404 에러를 낸다"""
    if todo_id not in todos:
        # return 이 아니라 raise!  raise 하는 순간 함수가 멈추고
        # FastAPI 가 {"detail": "..."} 와 404 를 응답으로 보낸다.
        raise HTTPException(status_code=404, detail="할 일을 찾을 수 없습니다")
    return todos[todo_id]


# status.HTTP_201_CREATED 는 그냥 숫자 201 이다. 이름이 있어 읽기 쉬울 뿐.
@app.post("/todos", status_code=status.HTTP_201_CREATED)
def create_todo(data: TodoCreate) -> TodoRead:
    global next_id          # 함수 밖의 변수를 바꾸려면 global 선언이 필요하다
    todo = TodoRead(id=next_id, title=data.title, done=data.done)
    todos[todo.id] = todo
    next_id += 1            # 개수(len)로 번호를 매기면 삭제 후 번호가 겹칠 수 있다
    return todo


@app.get("/todos")
def list_todos() -> list[TodoRead]:
    return list(todos.values())


@app.get("/todos/{todo_id}")
def get_todo(todo_id: int) -> TodoRead:
    return find_todo(todo_id)


@app.patch("/todos/{todo_id}")
def update_todo(todo_id: int, data: TodoUpdate) -> TodoRead:
    todo = find_todo(todo_id)
    # model_dump() = 모델을 딕셔너리로 변환
    # exclude_none=True → 안 보낸(None) 값은 빼서 기존 값을 지킨다
    #   {"done": true} 만 보냄 → {"done": True} → done 만 바뀜
    for name, value in data.model_dump(exclude_none=True).items():
        setattr(todo, name, value)      # todo.done = True 와 같은 뜻
    return todo


@app.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(todo_id: int) -> None:
    find_todo(todo_id)
    del todos[todo_id]


# ---------------------------------------------------------------------
# 직접 해보기
#   1) /docs 에서 생성 → 조회 → 수정 → 삭제 → 다시 조회(404) 순서로 실행하기
#   2) 같은 제목이 이미 있으면 409 에러를 내도록 create_todo 고치기
# ---------------------------------------------------------------------
