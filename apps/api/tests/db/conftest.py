"""Database tests run against a real Postgres test database (`<db>_test`), migrated with Alembic.

Skipped when Postgres is not reachable. Locally: start the c2e-db container (see README).
"""

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

import asyncpg
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.db import get_session
from app.core.security import create_access_token
from app.users.models import User, UserRole, UserStatus

API_ROOT = Path(__file__).resolve().parents[2]
TEST_URL = make_url(get_settings().database_url).set(
    database=f"{make_url(get_settings().database_url).database}_test"
)


def _asyncpg_dsn(database: str) -> str:
    return TEST_URL.set(drivername="postgresql", database=database).render_as_string(
        hide_password=False
    )


async def _ensure_test_database() -> None:
    conn = await asyncpg.connect(_asyncpg_dsn("postgres"))
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", TEST_URL.database
        )
        if not exists:
            await conn.execute(f'CREATE DATABASE "{TEST_URL.database}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session")
def migrated_test_db() -> str:
    import asyncio

    try:
        asyncio.run(_ensure_test_database())
    except (OSError, asyncpg.PostgresError) as exc:
        pytest.skip(f"Postgres not reachable for DB tests: {exc}")
    url = TEST_URL.render_as_string(hide_password=False)
    env = {**os.environ, "DATABASE_URL": url}
    for args in (["downgrade", "base"], ["upgrade", "head"]):
        subprocess.run(
            [sys.executable, "-m", "alembic", *args],
            cwd=API_ROOT,
            env=env,
            check=True,
            capture_output=True,
        )
    return url


@pytest.fixture
async def engine(migrated_test_db: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_test_db)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        yield s


# ---------------------------------------------------------------- app + auth helpers


@pytest.fixture
def session_factory(engine: AsyncEngine) -> "async_sessionmaker[AsyncSession]":
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def override_db(session_factory: "async_sessionmaker[AsyncSession]") -> Callable[[FastAPI], None]:
    """Point an app's get_session dependency at the test database."""

    async def _get_test_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as s:
            yield s

    def _apply(app: FastAPI) -> None:
        app.dependency_overrides[get_session] = _get_test_session

    return _apply


@pytest.fixture
def make_user(
    session_factory: "async_sessionmaker[AsyncSession]",
) -> Callable[..., Awaitable[tuple[User, str]]]:
    """Create a user in the test DB and return (user, bearer access token)."""

    async def _make(
        role: UserRole = UserRole.PLAYER, status: UserStatus = UserStatus.ACTIVE
    ) -> tuple[User, str]:
        async with session_factory() as s:
            user = User(phone=f"+2547{uuid.uuid4().int % 10**8:08d}", role=role, status=status)
            s.add(user)
            await s.commit()
        return user, create_access_token(user.id, role.value)

    return _make


def client_for(app: FastAPI) -> AsyncClient:
    """Each client gets its own IP, so rate-limit counters never leak between tests."""
    ip = f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"
    return AsyncClient(transport=ASGITransport(app=app, client=(ip, 50000)), base_url="http://test")
