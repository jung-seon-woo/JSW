# =====================================================================
# STEP 7. 회원가입과 로그인 - 비밀번호 해시 + JWT 토큰
# =====================================================================
# 실행:  uv run fastapi dev step07_auth.py
# 확인:  /docs 에서 POST /signup 으로 가입 → 오른쪽 위 [Authorize] 버튼으로 로그인
#        → GET /me 실행
#
# HTTP 는 기억력이 없다. 요청이 올 때마다 서버는 "누구세요?" 상태다.
# 그래서 로그인하면 토큰(놀이공원 손목 밴드)을 주고, 다음 요청부터 보여주게 한다.
#
#   1) POST /login (아이디+비밀번호) ──▶ 서버: 확인 후 토큰 발급
#   2) GET /me  (헤더에 토큰 첨부)   ──▶ 서버: 토큰 확인 → "아, 민수님이군요"
#
# 인증(Authentication) = 너는 누구인가?        실패 → 401
# 인가(Authorization)  = 이걸 할 권한이 있나?   실패 → 403
#
# 로그인에만 집중하려고 이 단계는 회원을 메모리에 저장한다. (DB 와 합치기는 STEP 8)
# =====================================================================

import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

app = FastAPI(title="STEP 7 - 로그인")


# ---------------------------------------------------------------------
# 1. 비밀번호는 절대 그대로 저장하지 않는다 → 해시
# ---------------------------------------------------------------------
# 해시 = 되돌릴 수 없는 변환.  "1234abcd" → "$argon2id$v=19$..."
#   - DB 가 유출돼도 원래 비밀번호를 바로 알 수 없다
#   - 로그인할 때는 verify() 로 입력값이 저장된 해시와 맞는지만 확인한다
password_hash = PasswordHash.recommended()


# ---------------------------------------------------------------------
# 2. JWT = 서버의 서명이 들어간 토큰
# ---------------------------------------------------------------------
# 내용: {"sub": "minsu", "exp": 만료시각} + 비밀키로 만든 서명
#   - 내용을 고치면 서명이 안 맞아 들통난다 (위조 방지)
#   - 단, 내용은 누구나 읽을 수 있다! 비밀번호 같은 비밀은 넣지 말 것
#
# 비밀키가 새면 누구나 토큰을 위조할 수 있으므로 코드에 직접 적지 않는다.
# 여기서는 실행할 때마다 무작위로 만든다 → 서버를 재시작하면 다시 로그인해야 한다.
# (.env 파일로 고정하는 방법은 STEP 8)
SECRET_KEY = secrets.token_hex(32)
ALGORITHM = "HS256"
TOKEN_MINUTES = 30


def create_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": username, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


# ---------------------------------------------------------------------
# 3. 모델 - 비밀번호가 어디에 있고 없는지 보자
# ---------------------------------------------------------------------
class UserCreate(BaseModel):         # 가입 요청: 원래 비밀번호를 받는다
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=100)


class UserInDB(BaseModel):           # 저장: 해시만 보관한다
    username: str
    hashed_password: str


class UserRead(BaseModel):           # 응답: 비밀번호 관련 정보가 아예 없다
    username: str


class Token(BaseModel):              # 이름은 OAuth2 표준에 정해져 있다
    access_token: str
    token_type: str = "bearer"


users: dict[str, UserInDB] = {}


# ---------------------------------------------------------------------
# 4. 회원가입 / 로그인
# ---------------------------------------------------------------------
@app.post("/signup", status_code=status.HTTP_201_CREATED, response_model=UserRead)
def signup(data: UserCreate):
    if data.username in users:
        raise HTTPException(status_code=409, detail="이미 있는 아이디입니다")
    user = UserInDB(
        username=data.username,
        hashed_password=password_hash.hash(data.password),
    )
    users[user.username] = user
    return user                      # response_model 덕분에 해시는 응답에서 빠진다


# OAuth2PasswordRequestForm: 로그인은 표준에 따라 JSON 이 아닌 폼 형식으로 받는다.
# Depends() 처럼 비워 두면 앞에 적은 타입(클래스) 자체를 의존성으로 쓴다는 뜻이다.
@app.post("/login")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> Token:
    user = users.get(form.username)
    if user is None or not password_hash.verify(form.password, user.hashed_password):
        # "없는 아이디"와 "틀린 비밀번호"를 구분해 알려주지 않는다.
        # 공격자에게 어떤 아이디가 존재하는지 힌트를 주기 때문.
        raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 틀렸습니다")
    return Token(access_token=create_token(user.username))


# ---------------------------------------------------------------------
# 5. 로그인한 사용자 알아내기 - STEP 5 의 "문지기" 의존성
# ---------------------------------------------------------------------
# 요청 헤더 "Authorization: Bearer 토큰" 에서 토큰을 꺼내준다. 없으면 자동으로 401.
# tokenUrl 은 /docs 의 [Authorize] 버튼이 로그인할 주소.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


# 의존성이 다른 의존성을 사용할 수도 있다:  토큰 꺼내기 → 사용자 찾기 → 엔드포인트
def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> UserInDB:
    error = HTTPException(
        status_code=401,
        detail="로그인이 필요합니다",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # 서명과 만료 시각을 함께 검사한다. 문제가 있으면 예외 발생
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.InvalidTokenError:
        raise error
    user = users.get(payload.get("sub"))
    if user is None:
        raise error
    return user


CurrentUser = Annotated[UserInDB, Depends(get_current_user)]


# CurrentUser 를 인자로 적기만 하면 "로그인 필수" API 가 된다
@app.get("/me", response_model=UserRead)
def read_me(user: CurrentUser):
    return user


# ---------------------------------------------------------------------
# 직접 해보기
#   1) 로그인하지 않고 GET /me 실행 → 401 확인
#   2) TOKEN_MINUTES 를 0 으로 바꾸고 로그인해 보기 → 바로 만료되어 401
#   3) signup 에 print(user) 를 넣어 해시가 어떻게 생겼는지 보기
#      같은 비밀번호로 두 명을 가입시키면 해시가 같을까?
# ---------------------------------------------------------------------
