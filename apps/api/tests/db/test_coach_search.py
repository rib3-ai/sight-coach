"""Public coach directory: search filters, sorting, ratings and the public coach profile.

Each test makes its own game and searches with `game=<slug>`, so coaches created by other
tests never leak into the results.
"""

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.bookings.models import Booking, BookingStatus
from app.coaches.models import (
    CoachCredential,
    CoachProfile,
    CredentialType,
    Delivery,
    ReviewStatus,
    VerificationStatus,
)
from app.core.dates import kenya_today
from app.core.models import Game
from app.main import create_app
from app.reviews.models import Review, ReviewDirection, ReviewVisibility
from app.users.models import User, UserRole, UserStatus
from tests.db.conftest import client_for

MakeUser = Callable[..., Awaitable[tuple[User, str]]]
Factory = async_sessionmaker[AsyncSession]
SEARCH = "/api/v1/coaches"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def client(override_db: Callable[[FastAPI], None]) -> AsyncIterator[AsyncClient]:
    app = create_app()
    override_db(app)
    async with client_for(app) as c:
        yield c


@pytest.fixture
async def game(session_factory: Factory) -> Game:
    async with session_factory() as s:
        g = Game(slug=f"g-{uuid.uuid4().hex[:10]}", name="Test game")
        s.add(g)
        await s.commit()
    return g


class Coaches:
    """Builds coaches through the real API, then adjusts admin-only fields in the DB."""

    def __init__(
        self, client: AsyncClient, make_user: MakeUser, factory: Factory, game: Game
    ) -> None:
        self.client, self.make_user, self.factory, self.game = client, make_user, factory, game

    async def make(
        self,
        name: str,
        *,
        prices: tuple[int, ...] = (100_000,),
        in_person: bool = False,
        languages: tuple[str, ...] = ("en",),
        roles: tuple[str, ...] = (),
        tier: int = 0,
        rules: tuple[int, ...] = (),
    ) -> tuple[User, str, str]:
        user, token = await self.make_user(UserRole.COACH)
        profile = {
            "display_name": name,
            "languages": list(languages),
            "offers_in_person": in_person,
            "games": [{"game_id": str(self.game.id), "roles_coached": list(roles)}],
        }
        res = await self.client.patch("/api/v1/coaches/me", json=profile, headers=_auth(token))
        assert res.status_code == 200, res.text
        coach_id = res.json()["data"]["id"]
        for price in prices:
            res = await self.client.post(
                "/api/v1/coaches/me/services",
                json={
                    "game_id": str(self.game.id),
                    "type": "single_session",
                    "title": "Session",
                    "duration_min": 60,
                    "price_minor": price,
                    "delivery": "in_person" if in_person else "online",
                },
                headers=_auth(token),
            )
            assert res.status_code == 201, res.text
        if rules:
            res = await self.client.post(
                "/api/v1/coaches/me/availability",
                json={
                    "rules": [
                        {"weekday": d, "start_time": "18:00", "end_time": "20:00"} for d in rules
                    ]
                },
                headers=_auth(token),
            )
            assert res.status_code == 200, res.text
        if tier:
            async with self.factory() as s:
                p = await s.get(CoachProfile, uuid.UUID(coach_id))
                assert p is not None
                p.verification_tier = tier
                p.verification_status = VerificationStatus.VERIFIED
                await s.commit()
        return user, token, coach_id

    async def add_reviews(self, coach_user: User, coach_id: str, ratings: list[int]) -> None:
        """One completed booking + published review per rating."""
        player, ptoken = await self.make_user(UserRole.PLAYER)
        res = await self.client.patch(
            "/api/v1/players/me", json={"display_name": "Reviewer"}, headers=_auth(ptoken)
        )
        player_profile_id = uuid.UUID(res.json()["data"]["id"])
        coach_page = (await self.client.get(f"{SEARCH}/{coach_id}")).json()["data"]
        service_id = uuid.UUID(coach_page["services"][0]["id"])
        async with self.factory() as s:
            for rating in ratings:
                booking = Booking(
                    player_id=player_profile_id,
                    coach_id=uuid.UUID(coach_id),
                    service_id=service_id,
                    status=BookingStatus.COMPLETED,
                    delivery=Delivery.ONLINE,
                    price_minor=100_000,
                    platform_fee_minor=10_000,
                    coach_net_minor=90_000,
                )
                s.add(booking)
                await s.flush()
                s.add(
                    Review(
                        booking_id=booking.id,
                        direction=ReviewDirection.PLAYER_TO_COACH,
                        reviewer_id=player.id,
                        subject_id=coach_user.id,
                        rating_overall=rating,
                        criteria_ratings={},
                        status=ReviewVisibility.PUBLISHED,
                    )
                )
            await s.commit()

    async def search(self, **params: Any) -> dict[str, Any]:
        res = await self.client.get(SEARCH, params={"game": self.game.slug, **params})
        assert res.status_code == 200, res.text
        body: dict[str, Any] = res.json()
        return body

    async def names(self, **params: Any) -> list[str]:
        return [c["display_name"] for c in (await self.search(**params))["data"]]


@pytest.fixture
def coaches(
    client: AsyncClient, make_user: MakeUser, session_factory: Factory, game: Game
) -> Coaches:
    return Coaches(client, make_user, session_factory, game)


# ---------------------------------------------------------------- listing


async def test_search_is_public_and_paginated(coaches: Coaches) -> None:
    for i in range(3):
        await coaches.make(f"Coach {i}")
    body = await coaches.search(limit=2)
    assert body["meta"] == {"limit": 2, "offset": 0, "total": 3}
    assert len(body["data"]) == 2
    second = await coaches.search(limit=2, offset=2)
    assert len(second["data"]) == 1
    seen = {c["id"] for c in body["data"]} | {c["id"] for c in second["data"]}
    assert len(seen) == 3  # stable order: no duplicates across pages


async def test_hidden_coaches(
    coaches: Coaches, make_user: MakeUser, client: AsyncClient, session_factory: Factory
) -> None:
    await coaches.make("Visible")
    no_services, _, _ = await coaches.make("No services", prices=())
    suspended, _, suspended_id = await coaches.make("Suspended")
    inactive, _, _ = await coaches.make("Inactive account")
    async with session_factory() as s:
        p = await s.get(CoachProfile, uuid.UUID(suspended_id))
        u = await s.get(User, inactive.id)
        assert p is not None and u is not None
        p.verification_status = VerificationStatus.SUSPENDED
        u.status = UserStatus.SUSPENDED
        await s.commit()
    assert await coaches.names() == ["Visible"]
    assert (await client.get(f"{SEARCH}/{suspended_id}")).status_code == 404


# ---------------------------------------------------------------- filters


async def test_price_filters_and_from_price(coaches: Coaches) -> None:
    await coaches.make("Cheap", prices=(50_000, 300_000))
    await coaches.make("Pricey", prices=(400_000,))
    body = await coaches.search(sort="price_asc")
    assert [(c["display_name"], c["from_price_minor"]) for c in body["data"]] == [
        ("Cheap", 50_000),
        ("Pricey", 400_000),
    ]
    assert body["data"][0]["currency"] == "KES"
    assert await coaches.names(min_price=200_000, sort="price_asc") == ["Cheap", "Pricey"]
    # from_price reflects the matching services only
    body = await coaches.search(min_price=200_000, sort="price_asc")
    assert body["data"][0]["from_price_minor"] == 300_000
    assert await coaches.names(max_price=100_000) == ["Cheap"]
    assert await coaches.names(sort="price_desc") == ["Pricey", "Cheap"]


async def test_invalid_filters(coaches: Coaches, client: AsyncClient) -> None:
    res = await client.get(SEARCH, params={"min_price": 500, "max_price": 100})
    assert res.json()["error"]["code"] == "invalid_price_range"
    yesterday = (kenya_today() - timedelta(days=1)).isoformat()
    res = await client.get(SEARCH, params={"available_on": yesterday})
    assert res.json()["error"]["code"] == "available_on_in_past"
    for bad in ({"min_price": 1.5}, {"sort": "random"}, {"delivery": "teleport"}):
        assert (await client.get(SEARCH, params=bad)).status_code == 422


async def test_delivery_language_role_filters(coaches: Coaches) -> None:
    await coaches.make("Online EN", languages=("en",), roles=("Attack",))
    await coaches.make("Nairobi SW", in_person=True, languages=("sw", "en"), roles=("defence",))
    assert await coaches.names(delivery="in_person") == ["Nairobi SW"]
    assert await coaches.names(language="sw") == ["Nairobi SW"]
    assert sorted(await coaches.names(language="EN")) == ["Nairobi SW", "Online EN"]
    assert await coaches.names(role="attack") == ["Online EN"]  # roles are case-insensitive
    assert await coaches.names(role="goalkeeping") == []


async def test_verified_filter_and_relevance(coaches: Coaches) -> None:
    await coaches.make("Unverified")
    await coaches.make("Tier 2", tier=2)
    await coaches.make("Tier 1", tier=1)
    assert await coaches.names() == ["Tier 2", "Tier 1", "Unverified"]
    assert await coaches.names(verified=True) == ["Tier 2", "Tier 1"]


async def test_available_on(coaches: Coaches) -> None:
    target = kenya_today() + timedelta(days=7)
    await coaches.make("Has rule", rules=(target.weekday(),))
    await coaches.make("Other day", rules=((target.weekday() + 1) % 7,))
    _, token, _ = await coaches.make("Has slot")
    start = datetime.combine(target, datetime.min.time(), tzinfo=UTC) + timedelta(hours=12)
    res = await coaches.client.post(
        "/api/v1/coaches/me/availability",
        json={
            "slots": [
                {
                    "starts_at": start.isoformat(),
                    "ends_at": (start + timedelta(hours=1)).isoformat(),
                }
            ]
        },
        headers=_auth(token),
    )
    assert res.status_code == 200
    assert sorted(await coaches.names(available_on=target.isoformat())) == ["Has rule", "Has slot"]


# ---------------------------------------------------------------- ratings


async def test_rating_hidden_until_enough_reviews(coaches: Coaches) -> None:
    new_user, _, new_id = await coaches.make("New coach")
    est_user, _, est_id = await coaches.make("Established")
    await coaches.add_reviews(new_user, new_id, [5, 5])
    await coaches.add_reviews(est_user, est_id, [4, 4, 5])

    by_name = {c["display_name"]: c for c in (await coaches.search())["data"]}
    assert by_name["New coach"]["rating_avg"] is None  # "new" badge, not 5.0
    assert by_name["New coach"]["review_count"] == 2
    assert by_name["Established"]["rating_avg"] == pytest.approx(4.33)
    assert by_name["Established"]["verified_bookings_count"] == 3
    # Rated coaches come first when sorting by rating, even against a "perfect" new coach.
    assert await coaches.names(sort="rating") == ["Established", "New coach"]


# ---------------------------------------------------------------- public profile


async def test_public_profile(
    coaches: Coaches, client: AsyncClient, session_factory: Factory
) -> None:
    _, token, coach_id = await coaches.make("Kevo", prices=(200_000, 100_000), rules=(0,))
    async with session_factory() as s:
        for title, status in (("IEF L1", ReviewStatus.APPROVED), ("Pending", ReviewStatus.PENDING)):
            s.add(
                CoachCredential(
                    coach_id=uuid.UUID(coach_id),
                    type=CredentialType.CERTIFICATE,
                    title=title,
                    review_status=status,
                    reviewed_at=datetime.now(UTC) if status == ReviewStatus.APPROVED else None,
                )
            )
        await s.commit()

    res = await client.get(f"{SEARCH}/{coach_id}")  # no auth needed
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert [s["price_minor"] for s in data["services"]] == [100_000, 200_000]
    assert [c["title"] for c in data["verified_credentials"]] == ["IEF L1"]
    assert len(data["availability"]["rules"]) == 1
    assert data["rating_avg"] is None and data["review_count"] == 0
    assert "can_take_paid_bookings" not in data and "credentials" not in data


async def test_public_profile_unknown_is_404(client: AsyncClient) -> None:
    res = await client.get(f"{SEARCH}/{uuid.uuid4()}")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "coach_not_found"
