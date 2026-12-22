# ---------------------------------------------------------------------
# 회원 API
# ---------------------------------------------------------------------
# APIRouter = 작은 app. 여기에 등록해 두고 main.py 에서 한꺼번에 붙인다.
# 그래서 @app.post 가 아니라 @router.post 를 쓴다.

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ..database import SessionDep        # 점 두 개(..) = 한 단계 위 패키지
from ..models import Token, User, UserCreate, UserRead
from ..security import CurrentUser, create_token, password_hash

router = APIRouter(tags=["회원"])        # tags = /docs 에서 묶어 보여줄 이름


@router.post("/signup", status_code=status.HTTP_201_CREATED, response_model=UserRead)
def signup(data: UserCreate, session: SessionDep):
    user = User(
        username=data.username,
        hashed_password=password_hash.hash(data.password),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        # username 이 unique 라서 중복이면 DB 가 저장을 거부한다.
        # 먼저 조회해서 확인하면 두 사람이 동시에 가입할 때 뚫릴 수 있어 DB 에 맡긴다.
        session.rollback()               # 실패한 작업 취소
        raise HTTPException(status_code=409, detail="이미 있는 아이디입니다")
    session.refresh(user)
    return user


@router.post("/login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
) -> Token:
    user = session.exec(select(User).where(User.username == form.username)).first()
    if user is None or not password_hash.verify(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 틀렸습니다")
    return Token(access_token=create_token(user.id))


@router.get("/me", response_model=UserRead)
def read_me(user: CurrentUser):
    return user
