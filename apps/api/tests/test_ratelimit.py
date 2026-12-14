"""Redis fixed-window rate limiting (OTP throttling, auth and payment endpoints)."""

import uuid
from collections.abc import AsyncIterator

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core import ratelimit
from app.core.errors import AppError
from app.core.ratelimit import check_rate_limit


@pytest.fixture(autouse=True)
async def fresh_redis() -> AsyncIterator[None]:
    ratelimit._redis = None  # the client is bound to the event loop; each test has its own loop
    try:
        await ratelimit.get_redis().ping()
    except (RedisConnectionError, OSError) as exc:
        pytest.skip(f"Redis not reachable: {exc}")
    yield
    await ratelimit.get_redis().aclose()
    ratelimit._redis = None


async def test_allows_up_to_limit_then_429() -> None:
    identity = f"+2547{uuid.uuid4().int % 10**8:08d}"
    for _ in range(3):
        await check_rate_limit("test_otp", identity, limit=3, window_s=60)
    with pytest.raises(AppError) as exc_info:
        await check_rate_limit("test_otp", identity, limit=3, window_s=60)
    assert exc_info.value.status_code == 429
    assert exc_info.value.code == "rate_limited"
    assert 0 < exc_info.value.details["retry_after_s"] <= 60


async def test_limits_are_per_identity() -> None:
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    await check_rate_limit("test_iso", a, limit=1, window_s=60)
    await check_rate_limit("test_iso", b, limit=1, window_s=60)  # b has its own bucket
    with pytest.raises(AppError):
        await check_rate_limit("test_iso", a, limit=1, window_s=60)
