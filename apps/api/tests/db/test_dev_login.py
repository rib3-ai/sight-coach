"""Dev-only login: works locally, never exists anywhere else, never in openapi.json."""

import uuid
from collections.abc import AsyncIterator, Callable

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

import app.main as main_module
import app.users.dev_router as dev_router_module
from app.core.config import Settings
from app.main import create_app
from tests.db.conftest import client_for

LOGIN = "/api/v1/dev/login"
STAGING = Settings(environment="staging", jwt_secret="s" * 48)


def _phone() -> str:
    return f"07{uuid.uuid4().int % 10**8:08d}"  # Kenyan local format, normalised to +2547...


@pytest.fixture
async def client(override_db: Callable[[FastAPI], None]) -> AsyncIterator[AsyncClient]:
    app = create_app()
    override_db(app)
    async with client_for(app) as c:
        yield c


async def test_dev_login_creates_user_and_token_works(client: AsyncClient) -> None:
    phone = _phone()
    res = await client.post(LOGIN, json={"phone": phone, "role": "coach"})
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert data["is_new_user"] is True
    assert data["user"]["role"] == "coach"
    assert data["user"]["phone"] == "+254" + phone[1:]

    me = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["data"]["id"] == data["user"]["id"]

    again = await client.post(LOGIN, json={"phone": phone, "role": "coach"})
    assert again.json()["data"]["is_new_user"] is False
    assert again.json()["data"]["user"]["id"] == data["user"]["id"]


async def test_dev_login_defaults_to_player_and_rejects_role_change(client: AsyncClient) -> None:
    phone = _phone()
    res = await client.post(LOGIN, json={"phone": phone})
    assert res.json()["data"]["user"]["role"] == "player"
    res = await client.post(LOGIN, json={"phone": phone, "role": "admin"})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "dev_role_mismatch"


async def test_dev_login_rejects_invalid_phone(client: AsyncClient) -> None:
    res = await client.post(LOGIN, json={"phone": "12"})
    assert res.status_code == 422


async def test_not_mounted_outside_local(
    monkeypatch: pytest.MonkeyPatch, override_db: Callable[[FastAPI], None]
) -> None:
    monkeypatch.setattr(main_module, "get_settings", lambda: STAGING)
    app = create_app(dev_routes=True)  # even if asked for explicitly
    override_db(app)
    assert not any(getattr(r, "path", "").startswith("/api/v1/dev") for r in app.routes)
    async with client_for(app) as c:
        res = await c.post(LOGIN, json={"phone": _phone()})
    assert res.status_code == 404


async def test_handler_refuses_outside_local_even_if_mounted(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dev_router_module, "get_settings", lambda: STAGING)
    res = await client.post(LOGIN, json={"phone": _phone()})
    assert res.status_code == 404


def test_dev_routes_are_not_in_exported_contract() -> None:
    paths = create_app(dev_routes=False).openapi()["paths"]
    assert not [p for p in paths if p.startswith("/api/v1/dev")]
    assert "/api/v1/dev/login" in create_app().openapi()["paths"]  # visible in local /docs
