"""Idempotency keys on every endpoint that creates a payment, payout or refund (Section 7, 8.8).

Usage in an endpoint:

    @router.post("/bookings/{id}/cancel")
    async def cancel(idem: Annotated[Idempotency, Depends(idempotency("booking.cancel"))], ...):
        if (replay := idem.replay()) is not None:
            return replay
        ...do the work...
        await idem.save(200, body)
        await session.commit()
        return body

A retry with the same key and the same request returns the stored response. The same key
with a different request (or from a different user) is rejected with 409.
"""

import hashlib
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.deps import CurrentUser, SessionDep
from app.core.errors import AppError
from app.core.models import IdempotencyKey

IdempotencyHeader = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)]


class Idempotency:
    def __init__(self, record: IdempotencyKey, session: SessionDep, *, is_replay: bool) -> None:
        self._record = record
        self._session = session
        self.is_replay = is_replay

    @property
    def key(self) -> str:
        return self._record.key

    def replay(self) -> JSONResponse | None:
        """The stored response if this request already completed, else None."""
        if not self.is_replay or self._record.status_code is None:
            return None
        return JSONResponse(status_code=self._record.status_code, content=self._record.response)

    async def save(self, status_code: int, response: dict[str, Any]) -> None:
        """Store the final response. Call before committing the endpoint's transaction."""
        self._record.status_code = status_code
        self._record.response = response
        await self._session.flush()


def _request_hash(user_id: str, method: str, path: str, body: bytes) -> str:
    h = hashlib.sha256()
    for part in (user_id.encode(), method.encode(), path.encode(), body):
        h.update(part)
        h.update(b"\x00")
    return h.hexdigest()


def idempotency(scope: str) -> Callable[..., Awaitable[Idempotency]]:
    async def _dep(
        request: Request, session: SessionDep, user: CurrentUser, key: IdempotencyHeader
    ) -> Idempotency:
        request_hash = _request_hash(
            str(user.id), request.method, request.url.path, await request.body()
        )
        existing = await session.get(IdempotencyKey, (scope, key))
        if existing is not None:
            if existing.request_hash != request_hash:
                raise AppError(
                    409,
                    "idempotency_key_reused",
                    "This Idempotency-Key was used for another request",
                )
            if existing.status_code is None:
                raise AppError(
                    409, "idempotency_request_in_progress", "A request with this key is in progress"
                )
            return Idempotency(existing, session, is_replay=True)

        record = IdempotencyKey(scope=scope, key=key, user_id=user.id, request_hash=request_hash)
        session.add(record)
        try:
            await session.flush()
        except IntegrityError as exc:  # concurrent request with the same key won the race
            await session.rollback()
            raise AppError(
                409, "idempotency_request_in_progress", "A request with this key is in progress"
            ) from exc
        return Idempotency(record, session, is_replay=False)

    return _dep
