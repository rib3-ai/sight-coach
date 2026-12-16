"""Player profiles, games, Skills Passport, coachability and the under-18 rule (Phase 1)."""

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, date, datetime

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.dates import age_on, kenya_today
from app.core.errors import AppError
from app.core.models import Game
from app.main import create_app
from app.players import service
from app.players.models import PassportSource, PlayerProfile, SkillsPassportEntry
from app.users.models import GuardianConsent, User, UserRole
from tests.db.conftest import client_for

MakeUser = Callable[..., Awaitable[tuple[User, str]]]
Factory = async_sessionmaker[AsyncSession]
P = "/api/v1/players"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _years_ago(years: int) -> str:
    """1 January, `years` years back: exactly that age today."""
    return date(kenya_today().year - years, 1, 1).isoformat()


ADULT_DOB = _years_ago(25)
MINOR_DOB = _years_ago(15)


@pytest.fixture
async def client(override_db: Callable[[FastAPI], None]) -> AsyncIterator[AsyncClient]:
    app = create_app()
    override_db(app)
    async with client_for(app) as c:
        yield c


@pytest.fixture
async def fc_game_id(session_factory: Factory) -> uuid.UUID:
    async with session_factory() as s:
        game = await s.scalar(select(Game).where(Game.slug == "ea-sports-fc"))
    assert game is not None, "schema v1 migration seeds ea-sports-fc"
    return game.id


async def _player_with_profile(
    client: AsyncClient, make_user: MakeUser, **fields: object
) -> tuple[User, str, dict[str, object]]:
    user, token = await make_user()
    res = await client.patch(
        f"{P}/me", json={"display_name": "Kevo Jr", **fields}, headers=_auth(token)
    )
    assert res.status_code == 200, res.text
    return user, token, res.json()["data"]


# ---------------------------------------------------------------- age helper


@pytest.mark.parametrize(
    ("dob", "on", "age"),
    [
        (date(2008, 6, 15), date(2026, 6, 14), 17),
        (date(2008, 6, 15), date(2026, 6, 15), 18),
        (date(2008, 2, 29), date(2026, 2, 28), 17),
        (date(2008, 2, 29), date(2026, 3, 1), 18),
    ],
)
def test_age_on(dob: date, on: date, age: int) -> None:
    assert age_on(dob, on) == age


# ---------------------------------------------------------------- profile


async def test_get_profile_before_creation_is_404(client: AsyncClient, make_user: MakeUser) -> None:
    _, token = await make_user()
    res = await client.get(f"{P}/me", headers=_auth(token))
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "player_profile_not_found"


async def test_first_patch_requires_display_name(client: AsyncClient, make_user: MakeUser) -> None:
    _, token = await make_user()
    res = await client.patch(f"{P}/me", json={"county": "Nairobi"}, headers=_auth(token))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "display_name_required"


async def test_create_then_update_profile(client: AsyncClient, make_user: MakeUser) -> None:
    user, token, data = await _player_with_profile(client, make_user, county="Nairobi")
    assert data["user_id"] == str(user.id)
    assert data["is_minor"] is None
    assert data["can_book"] is False
    assert data["games"] == [] and data["latest_coachability"] is None

    res = await client.patch(
        f"{P}/me", json={"bio": "Left back", "is_free_agent": True}, headers=_auth(token)
    )
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["bio"] == "Left back" and body["is_free_agent"] is True
    assert body["county"] == "Nairobi"  # untouched fields stay

    res = await client.get(f"{P}/me", headers=_auth(token))
    assert res.json()["data"]["bio"] == "Left back"


async def test_null_for_required_field_is_rejected(
    client: AsyncClient, make_user: MakeUser
) -> None:
    _, token, _ = await _player_with_profile(client, make_user)
    res = await client.patch(f"{P}/me", json={"display_name": None}, headers=_auth(token))
    assert res.status_code == 422


async def test_future_date_of_birth_is_rejected(client: AsyncClient, make_user: MakeUser) -> None:
    _, token = await make_user()
    future = date(kenya_today().year + 1, 1, 1).isoformat()
    res = await client.patch(
        f"{P}/me", json={"display_name": "Kid", "date_of_birth": future}, headers=_auth(token)
    )
    assert res.status_code == 422


async def test_date_of_birth_is_locked_once_set(client: AsyncClient, make_user: MakeUser) -> None:
    _, token, _ = await _player_with_profile(client, make_user, date_of_birth=MINOR_DOB)
    res = await client.patch(f"{P}/me", json={"date_of_birth": ADULT_DOB}, headers=_auth(token))
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "date_of_birth_locked"
    # Re-sending the same value is harmless.
    res = await client.patch(f"{P}/me", json={"date_of_birth": MINOR_DOB}, headers=_auth(token))
    assert res.status_code == 200


async def test_coach_cannot_use_player_routes(client: AsyncClient, make_user: MakeUser) -> None:
    _, token = await make_user(UserRole.COACH)
    res = await client.get(f"{P}/me", headers=_auth(token))
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden_role"


# ---------------------------------------------------------------- under-18 rule


async def test_adult_can_book(client: AsyncClient, make_user: MakeUser) -> None:
    _, _, data = await _player_with_profile(client, make_user, date_of_birth=ADULT_DOB)
    assert data["is_minor"] is False and data["can_book"] is True


async def test_minor_needs_verified_guardian_consent(
    client: AsyncClient, make_user: MakeUser, session_factory: Factory
) -> None:
    user, token, data = await _player_with_profile(client, make_user, date_of_birth=MINOR_DOB)
    assert data["is_minor"] is True and data["can_book"] is False

    async with session_factory() as s:
        with pytest.raises(AppError) as err:
            await service.ensure_player_can_book(s, user)
        assert err.value.code == "guardian_consent_required"

        # Unverified consent does not count.
        consent = GuardianConsent(
            player_user_id=user.id,
            guardian_name="Parent",
            guardian_phone="+254700000001",
            consent_text_version="v1",
        )
        s.add(consent)
        await s.commit()
        with pytest.raises(AppError):
            await service.ensure_player_can_book(s, user)

        consent.verified_at = datetime.now(UTC)
        await s.commit()
        await service.ensure_player_can_book(s, user)

    res = await client.get(f"{P}/me", headers=_auth(token))
    body = res.json()["data"]
    assert body["guardian_consent_verified"] is True and body["can_book"] is True


async def test_unknown_age_cannot_book(
    client: AsyncClient, make_user: MakeUser, session_factory: Factory
) -> None:
    user, _, _ = await _player_with_profile(client, make_user)
    async with session_factory() as s:
        with pytest.raises(AppError) as err:
            await service.ensure_player_can_book(s, user)
    assert err.value.code == "date_of_birth_required"


# ---------------------------------------------------------------- games


async def test_add_game_and_duplicate(
    client: AsyncClient, make_user: MakeUser, fc_game_id: uuid.UUID
) -> None:
    _, token, _ = await _player_with_profile(client, make_user)
    payload = {"game_id": str(fc_game_id), "platform": " PlayStation ", "rank": "Division 3"}
    res = await client.post(f"{P}/me/games", json=payload, headers=_auth(token))
    assert res.status_code == 201, res.text
    assert res.json()["data"]["platform"] == "playstation"

    res = await client.post(f"{P}/me/games", json=payload, headers=_auth(token))
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "game_already_added"

    res = await client.get(f"{P}/me", headers=_auth(token))
    assert len(res.json()["data"]["games"]) == 1


async def test_add_unknown_or_inactive_game(
    client: AsyncClient, make_user: MakeUser, session_factory: Factory
) -> None:
    _, token, _ = await _player_with_profile(client, make_user)
    async with session_factory() as s:
        retired = Game(slug=f"retired-{uuid.uuid4().hex[:8]}", name="Old", is_active=False)
        s.add(retired)
        await s.commit()
    for game_id in (uuid.uuid4(), retired.id):
        res = await client.post(
            f"{P}/me/games",
            json={"game_id": str(game_id), "platform": "pc"},
            headers=_auth(token),
        )
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "unknown_game"


async def test_add_game_without_profile_is_404(
    client: AsyncClient, make_user: MakeUser, fc_game_id: uuid.UUID
) -> None:
    _, token = await make_user()
    res = await client.post(
        f"{P}/me/games", json={"game_id": str(fc_game_id), "platform": "pc"}, headers=_auth(token)
    )
    assert res.status_code == 404


# ---------------------------------------------------------------- Skills Passport


async def test_passport_entry_is_always_self_and_unverified(
    client: AsyncClient, make_user: MakeUser
) -> None:
    _, token, _ = await _player_with_profile(client, make_user)
    res = await client.post(
        f"{P}/me/passport-entries",
        json={
            "type": "result",
            "title": "Top 8, Nairobi FC Cup",
            "objective_level": "national",
            "evidence_url": "https://www.youtube.com/watch?v=abc",
            # Attempts to self-verify are ignored: these fields are not part of the input.
            "source": "organiser",
            "verified_at": "2026-01-01T00:00:00Z",
        },
        headers=_auth(token),
    )
    assert res.status_code == 201, res.text
    data = res.json()["data"]
    assert data["source"] == "self" and data["verified_at"] is None


async def test_passport_evidence_must_be_https(client: AsyncClient, make_user: MakeUser) -> None:
    _, token, _ = await _player_with_profile(client, make_user)
    res = await client.post(
        f"{P}/me/passport-entries",
        json={"type": "highlight", "title": "Goal", "evidence_url": "http://example.com/x"},
        headers=_auth(token),
    )
    assert res.status_code == 422


# ---------------------------------------------------------------- coachability


async def test_coachability_latest_is_shown(client: AsyncClient, make_user: MakeUser) -> None:
    _, token, _ = await _player_with_profile(client, make_user)
    for score in (2, 4):
        res = await client.post(
            f"{P}/me/coachability",
            json={
                "listen_score": score,
                "change_score": score,
                "passion_score": 5,
                "availability_score": 3,
            },
            headers=_auth(token),
        )
        assert res.status_code == 201
        assert res.json()["data"]["self_reported"] is True
    latest = (await client.get(f"{P}/me", headers=_auth(token))).json()["data"][
        "latest_coachability"
    ]
    assert latest["listen_score"] == 4


async def test_coachability_score_range(client: AsyncClient, make_user: MakeUser) -> None:
    _, token, _ = await _player_with_profile(client, make_user)
    res = await client.post(
        f"{P}/me/coachability",
        json={"listen_score": 6, "change_score": 1, "passion_score": 1, "availability_score": 1},
        headers=_auth(token),
    )
    assert res.status_code == 422


# ---------------------------------------------------------------- public view


async def test_public_view_shows_only_verified_entries(
    client: AsyncClient, make_user: MakeUser, session_factory: Factory
) -> None:
    _, token, data = await _player_with_profile(
        client, make_user, date_of_birth=ADULT_DOB, county="Mombasa", bio="private-ish"
    )
    await client.post(
        f"{P}/me/passport-entries",
        json={"type": "result", "title": "Self claim"},
        headers=_auth(token),
    )
    coach_user, coach_token = await make_user(UserRole.COACH)
    async with session_factory() as s:
        s.add(
            SkillsPassportEntry(
                player_id=uuid.UUID(str(data["id"])),
                type="assessment",
                title="Coach assessed",
                source=PassportSource.COACH,
                verified_by=coach_user.id,
                verified_at=datetime.now(UTC),
            )
        )
        await s.commit()

    res = await client.get(f"{P}/{data['id']}", headers=_auth(coach_token))
    assert res.status_code == 200
    public = res.json()["data"]
    assert public["county"] == "Mombasa"
    assert "bio" not in public and "date_of_birth" not in public
    assert [e["title"] for e in public["verified_passport_entries"]] == ["Coach assessed"]


async def test_public_view_hides_county_for_minors(
    client: AsyncClient, make_user: MakeUser
) -> None:
    _, token, data = await _player_with_profile(
        client, make_user, date_of_birth=MINOR_DOB, county="Kisumu"
    )
    res = await client.get(f"{P}/{data['id']}", headers=_auth(token))
    assert res.json()["data"]["county"] is None


async def test_public_view_unknown_or_deleted_player(
    client: AsyncClient, make_user: MakeUser, session_factory: Factory
) -> None:
    user, token, data = await _player_with_profile(client, make_user)
    res = await client.get(f"{P}/{uuid.uuid4()}", headers=_auth(token))
    assert res.status_code == 404

    _, other_token = await make_user()
    async with session_factory() as s:
        db_user = await s.get(User, user.id)
        assert db_user is not None
        db_user.deleted_at = datetime.now(UTC)
        await s.commit()
        assert await s.get(PlayerProfile, uuid.UUID(str(data["id"]))) is not None
    res = await client.get(f"{P}/{data['id']}", headers=_auth(other_token))
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "player_not_found"
