# =====================================================================
# STEP 6. 데이터베이스 연결 - SQLModel + SQLite
# =====================================================================
# 실행:  uv run fastapi dev step06_database.py
#        → 같은 폴더에 step06.db 파일이 생긴다 (지우면 초기화)
#
# 지금까지는 변수(메모리)에 저장해서 서버를 끄면 데이터가 사라졌다.
# 데이터베이스(DB)는 디스크에 저장하므로 껐다 켜도 남아 있다.
#
#   SQLite   = 파일 하나가 곧 DB. 설치가 필요 없어 입문에 좋다.
#   ORM      = 파이썬 클래스 ↔ DB 테이블을 연결해 주는 도구 (SQL 을 대신 만들어 준다)
#   SQLModel = FastAPI 제작자가 만든 ORM. Pydantic 모델과 문법이 같다.
#
#   클래스 Todo ↔ 테이블 todo,   객체 1개 ↔ 행(row) 1개,   속성 ↔ 열(column)
# =====================================================================

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlmodel import Field, Session, SQLModel, create_engine, select


# ---------------------------------------------------------------------
# 1. 모델 - 공통 필드는 TodoBase 에 모아 두고 상속한다
# ---------------------------------------------------------------------
class TodoBase(SQLModel):
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


# table=True 가 붙은 클래스만 진짜 DB 테이블이 된다
class Todo(TodoBase, table=True):
    # primary_key = 각 행을 구분하는 고유 번호.
    # 저장 전에는 None 이고, 저장하면 DB 가 번호를 매겨 준다.
    id: int | None = Field(default=None, primary_key=True)


class TodoCreate(TodoBase):          # 요청용 (id 없음)
    pass


class TodoRead(TodoBase):            # 응답용 (id 있음)
    id: int


class TodoUpdate(SQLModel):          # 수정용 (전부 선택)
    title: str | None = Field(default=None, min_length=1, max_length=100)
    done: bool | None = None


# ---------------------------------------------------------------------
# 2. 엔진과 세션
# ---------------------------------------------------------------------
# 엔진(engine)   = DB 와의 연결을 관리하는 객체. 프로그램에 1개만 만든다.
# 세션(session)  = DB 와 나누는 한 번의 대화. 요청마다 새로 만들고 끝나면 닫는다.
DB_FILE = Path(__file__).parent / "step06.db"
engine = create_engine(
    f"sqlite:///{DB_FILE}",
    echo=True,                       # 실행되는 SQL 을 터미널에 보여준다 (공부용)
    # FastAPI 는 요청을 여러 스레드에서 처리할 수 있어 SQLite 의 스레드 제한을 푼다
    connect_args={"check_same_thread": False},
)


def get_session():
    with Session(engine) as session:  # STEP 5 의 yield 의존성!
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


# ---------------------------------------------------------------------
# 3. lifespan - 서버가 켜질 때 / 꺼질 때 할 일
# ---------------------------------------------------------------------
# yield 앞 = 시작할 때 1번,  yield 뒤 = 종료할 때 1번
@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)   # 테이블이 없으면 만든다 (있으면 그대로)
    yield


app = FastAPI(title="STEP 6 - 데이터베이스", lifespan=lifespan)


# ---------------------------------------------------------------------
# 4. CRUD - STEP 4 와 주소는 똑같고 저장 방식만 바뀌었다
# ---------------------------------------------------------------------
def get_todo_or_404(todo_id: int, session: SessionDep) -> Todo:
    todo = session.get(Todo, todo_id)      # 기본키로 1개 찾기, 없으면 None
    if todo is None:
        raise HTTPException(status_code=404, detail="할 일을 찾을 수 없습니다")
    return todo


CurrentTodo = Annotated[Todo, Depends(get_todo_or_404)]


@app.post("/todos", status_code=status.HTTP_201_CREATED, response_model=TodoRead)
def create_todo(data: TodoCreate, session: SessionDep):
    todo = Todo.model_validate(data)       # 요청 모델 → 테이블 모델로 변환
    session.add(todo)                      # 장바구니에 담기
    session.commit()                       # 결제 확정 = 실제로 DB 에 저장
    session.refresh(todo)                  # DB 가 매긴 id 등을 다시 읽어오기
    return todo


# response_model=... 은 STEP 3 의 "-> 타입" 과 같은 역할이다.
# 실제로는 Todo 를 return 하지만 응답은 TodoRead 모양으로 보내고 싶을 때 쓴다.
@app.get("/todos", response_model=list[TodoRead])
def list_todos(
    session: SessionDep,
    done: bool | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
):
    query = select(Todo)                         # SELECT ... FROM todo
    if done is not None:
        query = query.where(Todo.done == done)   # WHERE done = ?
    query = query.order_by(Todo.id).offset(offset).limit(limit)
    return session.exec(query).all()


@app.get("/todos/{todo_id}", response_model=TodoRead)
def get_todo(todo: CurrentTodo):
    return todo


@app.patch("/todos/{todo_id}", response_model=TodoRead)
def update_todo(todo: CurrentTodo, data: TodoUpdate, session: SessionDep):
    todo.sqlmodel_update(data.model_dump(exclude_none=True))
    session.add(todo)
    session.commit()
    session.refresh(todo)
    return todo


@app.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(todo: CurrentTodo, session: SessionDep) -> None:
    session.delete(todo)
    session.commit()


# ---------------------------------------------------------------------
# 직접 해보기
#   1) 할 일을 만들고 서버를 껐다 켠 뒤 목록 보기 → 이번에는 남아 있다!
#   2) 요청을 보내며 터미널에 찍히는 SQL (INSERT, SELECT ...) 읽어보기
#   3) TodoBase 에 필드를 추가하고 실행해 보기 → "no such column" 에러가 난다.
#      create_all 은 이미 있는 테이블을 고치지 않기 때문. step06.db 를 지우면 해결.
#      (실무에서는 데이터를 지우지 않으려고 Alembic 이라는 마이그레이션 도구를 쓴다)
# ---------------------------------------------------------------------
