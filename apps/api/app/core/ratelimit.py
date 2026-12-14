"""Fixed-window rate limiting in Redis (guide Sections 7 and 14: auth and payment endpoints,
OTP throttling).

As a dependency (keyed by client IP):
    @router.post("/auth/otp/request", dependencies=[Depends(rate_limit("otp_ip", 20, 3600))])

Inside an endpoint, keyed by something from the body (e.g. the phone number):
    await check_rate_limit("otp_phone", phone, limit=5, window_s=600)
"""

import time
from collections.abc import Awaitable, Callable

from fastapi import Request
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.deps import client_ip
from app.core.errors import AppError

_redis: Redis | None = None


def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _redis


async def check_rate_limit(name: str, identity: str, *, limit: int, window_s: int) -> None:
    now = int(time.time())
    window = now // window_s
    key = f"rl:{name}:{identity}:{window}"
    async with get_redis().pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, window_s)
        count, _ = await pipe.execute()
    if int(count) > limit:
        retry_after = (window + 1) * window_s - now
        raise AppError(
            429,
            "rate_limited",
            "Too many requests, try again later",
            {"retry_after_s": retry_after},
        )


def rate_limit(name: str, limit: int, window_s: int) -> Callable[[Request], Awaitable[None]]:
    async def _dep(request: Request) -> None:
        await check_rate_limit(name, client_ip(request), limit=limit, window_s=window_s)

    return _dep
