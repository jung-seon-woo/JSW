"""요청을 보낸 사람이 누구인지 알아내는 의존성 (FastAPI Depends)."""

import os
from typing import Annotated

from fastapi import Depends, Request, Response

from .. import service
from . import tokens

COOKIE = "board_session"
CLIENT_HEADER = "X-Board-Client"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def bearer(header: str | None) -> str | None:
    """'Authorization: Bearer 토큰' 헤더에서 토큰만 꺼낸다."""
    scheme, _, token = (header or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


def session_token(request: Request) -> str | None:
    """앱은 헤더로, 웹은 쿠키로 토큰을 보낸다."""
    token = bearer(request.headers.get("authorization"))
    if token:
        return token
    token = request.cookies.get(COOKIE)
    if token and request.method not in SAFE_METHODS and CLIENT_HEADER not in request.headers:
        # 쿠키는 브라우저가 자동으로 붙이므로 다른 사이트가 몰래 요청을 보낼 수 있다(CSRF).
        # 다른 사이트는 이 헤더를 붙일 수 없으므로, 헤더가 있으면 우리 화면이 보낸 요청이다.
        raise service.PermissionDenied(f"{CLIENT_HEADER} 헤더가 없는 요청입니다.")
    return token


def current_user_id(token: Annotated[str | None, Depends(session_token)]) -> int | None:
    """로그인한 사용자 번호. 토큰이 없거나 만료됐으면 None(손님).

    권한은 여기서 막지 않는다. service.py가 기능마다 검사한다.
    """
    return tokens.find_user(token, ("web", "app")) if token else None


def require_user_id(user_id: Annotated[int | None, Depends(current_user_id)]) -> int:
    if user_id is None:
        raise service.LoginError("로그인이 필요합니다.")
    return user_id


Token = Annotated[str | None, Depends(session_token)]
UserId = Annotated[int | None, Depends(current_user_id)]
LoginId = Annotated[int, Depends(require_user_id)]


def set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=tokens.DAYS["web"] * 24 * 60 * 60,
        httponly=True,
        samesite="lax",
        # HTTPS로 공개할 때는 BOARD_COOKIE_SECURE=1 로 켠다
        secure=os.environ.get("BOARD_COOKIE_SECURE") == "1",
    )
