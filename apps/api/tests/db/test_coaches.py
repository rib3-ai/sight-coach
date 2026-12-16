"""Coach profiles, games, services, credentials, availability and the paid-booking check."""

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.coaches import service
from app.coaches.models import CoachProfile, CoachService, VerificationStatus
from app.core.errors import AppError
from app.core.models import DomainEventRecord, Game
from app.main import create_app
from app.users.models import User, UserRole
from tests.db.conftest import client_for

MakeUser = Callable[..., Awaitable[tuple[User, str]]]
Factory = async_sessionmaker[AsyncSession]
C = "/api/v1/coaches/me"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def client(override_db: Callable[[FastAPI], None]) -> AsyncIterator[AsyncClient]:
    app = create_app()
    override_db(app)
    async with client_for(app) as c:
        yield c


@pytest.fixture
async def game_id(session_factory: Factory) -> uuid.UUID:
    async with session_factory() as s:
        game = await s.scalar(select(Game).where(Game.slug == "ea-sports-fc"))
    assert game is not None
    return game.id


@pytest.fixture
async def other_game_id(session_factory: Factory) -> uuid.UUID:
    async with session_factory() as s:
        game = Game(slug=f"nba-{uuid.uuid4().hex[:8]}", name="NBA")
        s.add(game)
        await s.commit()
    return game.id


async def _coach(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, **fields: Any
) -> tuple[User, str, dict[str, Any]]:
    user, token = await make_user(UserRole.COACH)
    body = {"display_name": "Coach Kevo", "games": [{"game_id": str(game_id)}], **fields}
    res = await client.patch(C, json=body, headers=_auth(token))
    assert res.status_code == 200, res.text
    return user, token, res.json()["data"]


def _service(game_id: uuid.UUID, **over: Any) -> dict[str, Any]:
    return {
        "game_id": str(game_id),
        "type": "single_session",
        "title": "1:1 tactics session",
        "duration_min": 60,
        "price_minor": 150_000,
        "delivery": "online",
        **over,
    }


# ---------------------------------------------------------------- profile


async def test_profile_lifecycle(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID
) -> None:
    user, token = await make_user(UserRole.COACH)
    assert (await client.get(C, headers=_auth(token))).status_code == 404
    res = await client.patch(C, json={"headline": "x"}, headers=_auth(token))
    assert res.json()["error"]["code"] == "display_name_required"

    _, token, data = await _coach(client, make_user, game_id, languages=["en", "sw", "en"])
    assert data["languages"] == ["en", "sw"]
    assert data["verification_status"] == "unverified" and data["verification_tier"] == 0
    assert data["can_take_paid_bookings"] is False
    assert data["offers_online"] is True and data["offers_in_person"] is False
    assert [g["game_id"] for g in data["games"]] == [str(game_id)]
    assert data["availability"] == {"rules": [], "slots": []}

    res = await client.patch(C, json={"bio": "IEF certified"}, headers=_auth(token))
    assert res.json()["data"]["bio"] == "IEF certified"
    assert len(res.json()["data"]["games"]) == 1  # games untouched when not sent


@pytest.mark.parametrize(
    "body",
    [
        {"languages": ["English"]},
        {"languages": None},
        {"games": [{"game_id": "00000000-0000-0000-0000-000000000001"}] * 2},
    ],
)
async def test_profile_validation(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, body: dict[str, Any]
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.patch(C, json=body, headers=_auth(token))
    assert res.status_code == 422


async def test_must_offer_a_delivery_mode(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.patch(C, json={"offers_online": False}, headers=_auth(token))
    assert res.json()["error"]["code"] == "no_delivery_mode"


async def test_unknown_game_in_profile(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.patch(
        C, json={"games": [{"game_id": str(uuid.uuid4())}]}, headers=_auth(token)
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "unknown_game"


async def test_player_cannot_use_coach_routes(client: AsyncClient, make_user: MakeUser) -> None:
    _, token = await make_user(UserRole.PLAYER)
    assert (await client.get(C, headers=_auth(token))).status_code == 403


# ---------------------------------------------------------------- services


async def test_create_service(client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.post(f"{C}/services", json=_service(game_id), headers=_auth(token))
    assert res.status_code == 201, res.text
    assert res.json()["data"]["currency"] == "KES" and res.json()["data"]["is_active"] is True
    profile = (await client.get(C, headers=_auth(token))).json()["data"]
    assert len(profile["services"]) == 1


@pytest.mark.parametrize(
    "over",
    [
        {"type": "monthly_subscription"},  # post-MVP
        {"type": "programme"},
        {"price_minor": 0},  # only discovery calls or pro bono can be free
        {"is_pro_bono": True},  # pro bono must be free
        {"session_count": 4},  # single session is one session
        {"type": "weekly_package", "session_count": 1},
        {"deposit_percent": 30},  # deposits are for in-person only
        {"price_minor": 15.5},  # never floats
        {"currency": "kes"},
    ],
)
async def test_service_rules(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, over: dict[str, Any]
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.post(f"{C}/services", json=_service(game_id, **over), headers=_auth(token))
    assert res.status_code == 422, over


@pytest.mark.parametrize(
    "over",
    [
        {"type": "discovery_call", "price_minor": 0, "duration_min": 20},
        {"is_pro_bono": True, "price_minor": 0},
        {"type": "weekly_package", "session_count": 4, "price_minor": 500_000},
    ],
)
async def test_valid_service_variants(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, over: dict[str, Any]
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.post(f"{C}/services", json=_service(game_id, **over), headers=_auth(token))
    assert res.status_code == 201, res.text


async def test_in_person_service_needs_in_person_profile(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    body = _service(game_id, delivery="in_person", deposit_percent=30)
    res = await client.post(f"{C}/services", json=body, headers=_auth(token))
    assert res.json()["error"]["code"] == "delivery_not_offered"

    await client.patch(C, json={"offers_in_person": True}, headers=_auth(token))
    res = await client.post(f"{C}/services", json=body, headers=_auth(token))
    assert res.status_code == 201
    assert res.json()["data"]["deposit_percent"] == 30

    # Can't stop offering in-person while an in-person service is active.
    res = await client.patch(C, json={"offers_in_person": False}, headers=_auth(token))
    assert res.json()["error"]["code"] == "active_services_conflict"


async def test_service_game_must_be_on_profile(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, other_game_id: uuid.UUID
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.post(f"{C}/services", json=_service(other_game_id), headers=_auth(token))
    assert res.json()["error"]["code"] == "game_not_in_profile"


async def test_cannot_remove_game_with_active_service(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, other_game_id: uuid.UUID
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    await client.post(f"{C}/services", json=_service(game_id), headers=_auth(token))
    res = await client.patch(
        C, json={"games": [{"game_id": str(other_game_id)}]}, headers=_auth(token)
    )
    assert res.json()["error"]["code"] == "game_in_use"
    # Adding a game while keeping the used one is fine.
    res = await client.patch(
        C,
        json={"games": [{"game_id": str(game_id)}, {"game_id": str(other_game_id)}]},
        headers=_auth(token),
    )
    assert res.status_code == 200 and len(res.json()["data"]["games"]) == 2


# ---------------------------------------------------------------- credentials


async def test_credential_goes_pending_and_emits_event(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, session_factory: Factory
) -> None:
    _, token, data = await _coach(client, make_user, game_id)
    res = await client.post(
        f"{C}/credentials",
        json={
            "type": "certificate",
            "title": "IEF Esports Coach Level 1",
            "issuer": "IEF",
            "evidence_url": "https://example.org/cert.pdf",
            "review_status": "approved",  # ignored: only admins approve
        },
        headers=_auth(token),
    )
    assert res.status_code == 201, res.text
    cred = res.json()["data"]
    assert cred["review_status"] == "pending" and cred["reviewed_at"] is None

    profile = (await client.get(C, headers=_auth(token))).json()["data"]
    assert profile["verification_status"] == "pending"
    assert profile["verification_tier"] == 0  # tier changes only by admin

    async with session_factory() as s:
        events = list(
            await s.scalars(
                select(DomainEventRecord).where(
                    DomainEventRecord.name == "coach.verification_submitted",
                    DomainEventRecord.payload["credential_id"].astext == cred["id"],
                )
            )
        )
    assert len(events) == 1
    assert events[0].payload["coach_id"] == data["id"]


async def test_credential_validation_and_suspension(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, session_factory: Factory
) -> None:
    _, token, data = await _coach(client, make_user, game_id)
    bad = {"type": "certificate", "title": "Cert", "evidence_url": "http://x.org/a"}
    assert (
        await client.post(f"{C}/credentials", json=bad, headers=_auth(token))
    ).status_code == 422
    future = {"type": "tournament", "title": "Cup", "credential_date": "2999-01-01"}
    res = await client.post(f"{C}/credentials", json=future, headers=_auth(token))
    assert res.status_code == 422

    async with session_factory() as s:
        profile = await s.get(CoachProfile, uuid.UUID(data["id"]))
        assert profile is not None
        profile.verification_status = VerificationStatus.SUSPENDED
        await s.commit()
    res = await client.post(
        f"{C}/credentials", json={"type": "reference", "title": "Ref"}, headers=_auth(token)
    )
    assert res.status_code == 403 and res.json()["error"]["code"] == "coach_suspended"


# ---------------------------------------------------------------- availability


def _iso(dt: datetime) -> str:
    return dt.isoformat()


async def test_availability_replace(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=2)
    body = {
        "rules": [
            {"weekday": 0, "start_time": "18:00", "end_time": "21:00"},
            {"weekday": 2, "start_time": "18:00", "end_time": "21:00", "capacity": 3},
        ],
        "slots": [{"starts_at": _iso(start), "ends_at": _iso(start + timedelta(hours=2))}],
    }
    res = await client.post(f"{C}/availability", json=body, headers=_auth(token))
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert [r["weekday"] for r in data["rules"]] == [0, 2]
    assert data["rules"][0]["timezone"] == "Africa/Nairobi"
    assert len(data["slots"]) == 1

    res = await client.post(
        f"{C}/availability",
        json={"rules": [{"weekday": 5, "start_time": "10:00", "end_time": "12:00"}]},
        headers=_auth(token),
    )
    assert [r["weekday"] for r in res.json()["data"]["rules"]] == [5]
    assert res.json()["data"]["slots"] == []
    profile = (await client.get(C, headers=_auth(token))).json()["data"]
    assert len(profile["availability"]["rules"]) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"rules": [{"weekday": 0, "start_time": "21:00", "end_time": "18:00"}]},
        {"rules": [{"weekday": 7, "start_time": "18:00", "end_time": "19:00"}]},
        {
            "rules": [
                {"weekday": 1, "start_time": "18:00", "end_time": "20:00"},
                {"weekday": 1, "start_time": "19:00", "end_time": "21:00"},
            ]
        },
        {"rules": [{"weekday": 1, "start_time": "18:00", "end_time": "20:00", "timezone": "Mars"}]},
        {"slots": [{"starts_at": "2999-01-01T10:00:00", "ends_at": "2999-01-01T11:00:00"}]},
        {"slots": [{"starts_at": "2020-01-01T10:00:00Z", "ends_at": "2020-01-01T11:00:00Z"}]},
        {"slots": [{"starts_at": "2999-01-01T10:00:00Z", "ends_at": "2999-01-03T10:00:00Z"}]},
        {
            "slots": [
                {"starts_at": "2999-01-01T10:00:00Z", "ends_at": "2999-01-01T12:00:00Z"},
                {"starts_at": "2999-01-01T11:00:00Z", "ends_at": "2999-01-01T13:00:00Z"},
            ]
        },
    ],
)
async def test_availability_validation(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, body: dict[str, Any]
) -> None:
    _, token, _ = await _coach(client, make_user, game_id)
    res = await client.post(f"{C}/availability", json=body, headers=_auth(token))
    assert res.status_code == 422, body


# ---------------------------------------------------------------- paid-booking check


async def test_tier0_coach_cannot_take_paid_bookings(
    client: AsyncClient, make_user: MakeUser, game_id: uuid.UUID, session_factory: Factory
) -> None:
    _, token, data = await _coach(client, make_user, game_id)
    paid = await client.post(f"{C}/services", json=_service(game_id), headers=_auth(token))
    free = await client.post(
        f"{C}/services",
        json=_service(game_id, type="discovery_call", price_minor=0, duration_min=20),
        headers=_auth(token),
    )
    async with session_factory() as s:
        paid_svc = await s.get(CoachService, uuid.UUID(paid.json()["data"]["id"]))
        free_svc = await s.get(CoachService, uuid.UUID(free.json()["data"]["id"]))
        assert paid_svc is not None and free_svc is not None

        with pytest.raises(AppError) as err:
            await service.ensure_coach_can_take_booking(s, paid_svc)
        assert err.value.code == "coach_not_verified"
        await service.ensure_coach_can_take_booking(s, free_svc)

        profile = await s.get(CoachProfile, uuid.UUID(data["id"]))
        assert profile is not None
        profile.verification_tier = 1
        profile.verification_status = VerificationStatus.VERIFIED
        await s.commit()
        await service.ensure_coach_can_take_booking(s, paid_svc)

        profile.verification_status = VerificationStatus.SUSPENDED
        await s.commit()
        with pytest.raises(AppError) as err:
            await service.ensure_coach_can_take_booking(s, free_svc)
        assert err.value.code == "coach_unavailable"
