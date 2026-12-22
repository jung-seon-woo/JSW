# ---------------------------------------------------------------------
# 할 일 API - 모든 기능이 로그인 필수, 내 것만 다룰 수 있다
# ---------------------------------------------------------------------

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import select

from ..database import SessionDep
from ..models import Todo, TodoCreate, TodoRead, TodoUpdate
from ..security import CurrentUser

# prefix 덕분에 아래에서 "" 는 /todos, "/{todo_id}" 는 /todos/{todo_id} 가 된다
router = APIRouter(prefix="/todos", tags=["할 일"])


def get_my_todo(todo_id: int, user: CurrentUser, session: SessionDep) -> Todo:
    """내 할 일을 찾는다. 없거나 남의 것이면 404"""
    todo = session.get(Todo, todo_id)
    # 남의 것일 때 403 을 주면 "그 번호가 존재한다"는 사실이 드러나므로 404 로 통일한다
    if todo is None or todo.owner_id != user.id:
        raise HTTPException(status_code=404, detail="할 일을 찾을 수 없습니다")
    return todo


MyTodo = Annotated[Todo, Depends(get_my_todo)]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TodoRead)
def create_todo(data: TodoCreate, user: CurrentUser, session: SessionDep):
    # 주인은 요청 내용이 아니라 토큰에서 알아낸 사용자로 정한다
    todo = Todo.model_validate(data, update={"owner_id": user.id})
    session.add(todo)
    session.commit()
    session.refresh(todo)
    return todo


@router.get("", response_model=list[TodoRead])
def list_todos(
    user: CurrentUser,
    session: SessionDep,
    done: bool | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
):
    query = select(Todo).where(Todo.owner_id == user.id)
    if done is not None:
        query = query.where(Todo.done == done)
    return session.exec(query.order_by(Todo.id).offset(offset).limit(limit)).all()


@router.get("/{todo_id}", response_model=TodoRead)
def get_todo(todo: MyTodo):
    return todo


@router.patch("/{todo_id}", response_model=TodoRead)
def update_todo(todo: MyTodo, data: TodoUpdate, session: SessionDep):
    todo.sqlmodel_update(data.model_dump(exclude_none=True))
    session.add(todo)
    session.commit()
    session.refresh(todo)
    return todo


@router.delete("/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(todo: MyTodo, session: SessionDep) -> None:
    session.delete(todo)
    session.commit()
