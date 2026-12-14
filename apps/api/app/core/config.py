"""Application settings, loaded from environment variables (and `apps/api/.env` locally).

Keys are declared for the team in `infra/env.example` (owned by Yasmin).
"""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Local/test only. Staging and production must set a long random JWT_SECRET (>= 32 bytes).
LOCAL_JWT_SECRET = "local-dev-only-jwt-secret-not-for-real-use"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Coach2Earn API"
    environment: Literal["local", "staging", "production"] = "local"
    debug: bool = False

    database_url: str = "postgresql+asyncpg://postgres:dev@localhost:5432/coach2earn"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = LOCAL_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    cors_origins: list[str] = ["http://localhost:3000"]
    # Only true behind Cloudflare/Render, where CF-Connecting-IP / X-Forwarded-For are set by
    # the proxy. Locally these headers are client-controlled and must not be trusted.
    trust_proxy_headers: bool = False

    @model_validator(mode="after")
    def _strong_secret_outside_local(self) -> "Settings":
        if self.environment != "local" and (
            self.jwt_secret == LOCAL_JWT_SECRET or len(self.jwt_secret.encode()) < 32
        ):
            raise ValueError("JWT_SECRET must be a unique value of at least 32 bytes")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
