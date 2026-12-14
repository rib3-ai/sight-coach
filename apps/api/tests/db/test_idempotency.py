"""Idempotency keys: retries never repeat money-moving work (guide Section 8.8)."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from app.core.deps import SessionDep
from app.core.errors import register_exception_handlers
from app.core.idempotency import Idempotency, idempotency
from app.users.models import User
from tests.db.conftest import client_for

MakeUser = Callable[..., Awaitable[tuple[User, str]]]


def _app(override_db: Callable[[FastAPI], None], calls: list[dict[str, Any]]) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)

    @app.post("/charge", status_code=201, response_model=None)
    async def charge(
        body: dict[str, Any],
        session: SessionDep,
        idem: Annotated[Idempotency, Depends(idempotency("test.charge"))],
    ) -> dict[str, Any] | JSONResponse:
        if (replay := idem.replay()) is not None:
            return replay
        calls.append(body)
        result = {"charge_no": len(calls), "amount_minor": body["amount_minor"]}
        await idem.save(201, result)
        await session.commit()
        return result

    override_db(app)
    return app


async def test_replay_returns_stored_response_without_repeating_work(
    override_db: Callable[[FastAPI], None], make_user: MakeUser
) -> None:
    calls: list[dict[str, Any]] = []
    _, token = await make_user()
    headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": "key-replay-0001"}
    async with client_for(_app(override_db, calls)) as c:
        first = await c.post("/charge", json={"amount_minor": 150_000}, headers=headers)
        second = await c.post("/charge", json={"amount_minor": 150_000}, headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json() == {"charge_no": 1, "amount_minor": 150_000}
    assert len(calls) == 1


async def test_same_key_different_request_is_409(
    override_db: Callable[[FastAPI], None], make_user: MakeUser
) -> None:
    calls: list[dict[str, Any]] = []
    _, token = await make_user()
    headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": "key-reuse-00001"}
    async with client_for(_app(override_db, calls)) as c:
        await c.post("/charge", json={"amount_minor": 100}, headers=headers)
        res = await c.post("/charge", json={"amount_minor": 999}, headers=headers)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "idempotency_key_reused"
    assert len(calls) == 1


async def test_same_key_other_user_is_409(
    override_db: Callable[[FastAPI], None], make_user: MakeUser
) -> None:
    calls: list[dict[str, Any]] = []
    _, token_a = await make_user()
    _, token_b = await make_user()
    key = {"Idempotency-Key": "key-shared-00001"}
    async with client_for(_app(override_db, calls)) as c:
        await c.post(
            "/charge",
            json={"amount_minor": 1},
            headers={"Authorization": f"Bearer {token_a}", **key},
        )
        res = await c.post(
            "/charge",
            json={"amount_minor": 1},
            headers={"Authorization": f"Bearer {token_b}", **key},
        )
    assert res.status_code == 409


async def test_missing_key_is_422(
    override_db: Callable[[FastAPI], None], make_user: MakeUser
) -> None:
    _, token = await make_user()
    async with client_for(_app(override_db, [])) as c:
        res = await c.post(
            "/charge", json={"amount_minor": 1}, headers={"Authorization": f"Bearer {token}"}
        )
    assert res.status_code == 422
