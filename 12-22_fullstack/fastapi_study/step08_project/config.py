# ---------------------------------------------------------------------
# 설정 - 환경마다 달라지는 값과 비밀 값은 코드 밖(.env)에 둔다
# ---------------------------------------------------------------------
# fastapi_study/.env 파일이나 환경변수에 SECRET_KEY=... 가 있으면
# 같은 이름의 필드(secret_key)에 자동으로 들어온다. 없으면 기본값을 쓴다.
# .env 는 .gitignore 에 있어서 깃허브에 올라가지 않는다. (비밀 유출 방지)

import secrets
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # default_factory = 기본값이 필요할 때 이 함수를 실행한다.
    # .env 에 없으면 실행할 때마다 새 키 → 서버 재시작 시 다시 로그인해야 한다.
    secret_key: str = Field(default_factory=lambda: secrets.token_hex(32))
    token_minutes: int = 30
    database_url: str = f"sqlite:///{BASE_DIR / 'app.db'}"


settings = Settings()
