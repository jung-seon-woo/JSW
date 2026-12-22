# ---------------------------------------------------------------------
# DB 연결 - 엔진 1개, 요청마다 세션 1개 (STEP 6)
# ---------------------------------------------------------------------

from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

from . import models  # noqa: F401  테이블 클래스를 먼저 불러와야 create_all 이 알 수 있다
from .config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},   # SQLite 전용 옵션
)


def create_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
