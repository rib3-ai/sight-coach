from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.core import ratelimit
from app.main import app


@pytest.fixture(autouse=True)
async def _fresh_redis_client() -> AsyncIterator[None]:
    """The Redis client is bound to an event loop, and each test gets its own loop."""
    ratelimit._redis = None
    yield
    if ratelimit._redis is not None:
        await ratelimit._redis.aclose()
        ratelimit._redis = None


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
