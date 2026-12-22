# ---------------------------------------------------------------------
# 모델 - table=True 는 DB 테이블, 나머지는 요청/응답 모양 (STEP 3, 6)
# ---------------------------------------------------------------------

from sqlmodel import Field, SQLModel


# ----- 회원 -----------------------------------------------------------
class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)   # unique = 중복 금지, index = 빠른 검색
    hashed_password: str


class UserCreate(SQLModel):
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=100)


class UserRead(SQLModel):
    id: int
    username: str


class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# ----- 할 일 ----------------------------------------------------------
class TodoBase(SQLModel):
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


class Todo(TodoBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    # 외래키(foreign key) = 다른 테이블의 행을 가리키는 번호
    # "이 할 일은 user 테이블의 몇 번 회원 것인가?"  회원 1명 : 할 일 여러 개
    owner_id: int = Field(foreign_key="user.id", index=True)


class TodoCreate(TodoBase):      # owner_id 를 받지 않는다! 남의 이름으로 만들 수 있기 때문
    pass


class TodoUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    done: bool | None = None


class TodoRead(TodoBase):
    id: int
