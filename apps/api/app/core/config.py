"""Application settings, loaded from environment variables (and `apps/api/.env` locally).

Keys are declared for the team in `infra/env.example` (owned by Yasmin).
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Coach2Earn API"
    environment: Literal["local", "staging", "production"] = "local"
    debug: bool = False

    database_url: str = "postgresql+asyncpg://postgres:dev@localhost:5432/coach2earn"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me-local-only"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
