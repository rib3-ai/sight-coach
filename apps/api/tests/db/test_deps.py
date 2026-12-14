"""Auth guards: every endpoint checks role and ownership (guide Section 7)."""

import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI

from app.core.deps import CurrentAdmin, CurrentUser, ensure_owner
from app.core.errors import register_exception_handlers
from app.core.security import create_access_token
from app.users.models import User, UserRole, UserStatus
from tests.db.conftest import client_for

MakeUser = Callable[..., Awaitable[tuple[User, str]]]


def _app(override_db: Callable[[FastAPI], None]) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/whoami")
    async def whoami(user: CurrentUser) -> dict[str, str]:
        return {"id": str(user.id), "role": user.role.value}

    @app.get("/admin-only")
    async def admin_only(user: CurrentAdmin) -> dict[str, bool]:
        return {"ok": True}

    @app.get("/owned/{owner_id}")
    async def owned(owner_id: uuid.UUID, user: CurrentUser) -> dict[str, bool]:
        ensure_owner(owner_id, user)
        return {"ok": True}

    override_db(app)
    return app


async def test_missing_token_is_401(override_db: Callable[[FastAPI], None]) -> None:
    async with client_for(_app(override_db)) as c:
        res = await c.get("/whoami")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "not_authenticated"


async def test_bad_token_is_401(override_db: Callable[[FastAPI], None]) -> None:
    async with client_for(_app(override_db)) as c:
        res = await c.get("/whoami", headers={"Authorization": "Bearer not-a-jwt"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "invalid_token"


async def test_token_for_unknown_user_is_401(override_db: Callable[[FastAPI], None]) -> None:
    token = create_access_token(uuid.uuid4(), "player")
    async with client_for(_app(override_db)) as c:
        res = await c.get("/whoami", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


async def test_valid_token_returns_user(
    override_db: Callable[[FastAPI], None], make_user: MakeUser
) -> None:
    user, token = await make_user(UserRole.COACH)
    async with client_for(_app(override_db)) as c:
        res = await c.get("/whoami", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json() == {"id": str(user.id), "role": "coach"}


async def test_suspended_user_is_403(
    override_db: Callable[[FastAPI], None], make_user: MakeUser
) -> None:
    _, token = await make_user(UserRole.PLAYER, UserStatus.SUSPENDED)
    async with client_for(_app(override_db)) as c:
        res = await c.get("/whoami", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "account_inactive"


async def test_wrong_role_is_403(
    override_db: Callable[[FastAPI], None], make_user: MakeUser
) -> None:
    _, player_token = await make_user(UserRole.PLAYER)
    _, admin_token = await make_user(UserRole.ADMIN)
    async with client_for(_app(override_db)) as c:
        denied = await c.get("/admin-only", headers={"Authorization": f"Bearer {player_token}"})
        allowed = await c.get("/admin-only", headers={"Authorization": f"Bearer {admin_token}"})
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden_role"
    assert allowed.status_code == 200


async def test_ownership(override_db: Callable[[FastAPI], None], make_user: MakeUser) -> None:
    owner, owner_token = await make_user(UserRole.PLAYER)
    _, other_token = await make_user(UserRole.PLAYER)
    _, admin_token = await make_user(UserRole.ADMIN)
    async with client_for(_app(override_db)) as c:
        path = f"/owned/{owner.id}"
        assert (
            await c.get(path, headers={"Authorization": f"Bearer {owner_token}"})
        ).status_code == 200
        other = await c.get(path, headers={"Authorization": f"Bearer {other_token}"})
        assert other.status_code == 403
        assert other.json()["error"]["code"] == "not_owner"
        assert (
            await c.get(path, headers={"Authorization": f"Bearer {admin_token}"})
        ).status_code == 200
