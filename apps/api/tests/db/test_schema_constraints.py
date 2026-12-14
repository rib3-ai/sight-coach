"""Spot-checks of schema v1 business constraints."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.bookings.models import Booking
from app.coaches.models import CoachProfile, CoachService, Delivery, ServiceType
from app.core.models import Game
from app.players.models import PlayerProfile
from app.users.models import User, UserRole


async def _setup(session: AsyncSession) -> tuple[PlayerProfile, CoachProfile, CoachService]:
    game = (await session.execute(select(Game).where(Game.slug == "ea-sports-fc"))).scalar_one()
    suffix = str(uuid.uuid4().int)[:9]
    player_user = User(phone=f"+2547{suffix}", role=UserRole.PLAYER)
    coach_user = User(phone=f"+2541{suffix}", role=UserRole.COACH)
    session.add_all([player_user, coach_user])
    await session.flush()
    player = PlayerProfile(user_id=player_user.id, display_name="Player")
    coach = CoachProfile(user_id=coach_user.id, display_name="Kevo", languages=["en", "sw"])
    session.add_all([player, coach])
    await session.flush()
    service = CoachService(
        coach_id=coach.id,
        game_id=game.id,
        type=ServiceType.SINGLE_SESSION,
        title="1:1",
        duration_min=60,
        price_minor=200_000,
        delivery=Delivery.ONLINE,
    )
    session.add(service)
    await session.flush()
    return player, coach, service


def _booking(p: PlayerProfile, c: CoachProfile, s: CoachService, fee: int, net: int) -> Booking:
    start = datetime.now(UTC) + timedelta(days=1)
    return Booking(
        player_id=p.id,
        coach_id=c.id,
        service_id=s.id,
        delivery=Delivery.ONLINE,
        scheduled_start=start,
        scheduled_end=start + timedelta(hours=1),
        price_minor=200_000,
        platform_fee_minor=fee,
        coach_net_minor=net,
    )


async def test_booking_price_split_must_balance(session: AsyncSession) -> None:
    p, c, s = await _setup(session)
    session.add(_booking(p, c, s, fee=30_000, net=170_000))
    await session.commit()

    p, c, s = await _setup(session)
    session.add(_booking(p, c, s, fee=30_000, net=160_000))
    with pytest.raises(IntegrityError, match="price_split_balances"):
        await session.commit()


async def test_pro_bono_service_must_be_free(session: AsyncSession) -> None:
    _, _, s = await _setup(session)
    s.is_pro_bono = True
    with pytest.raises(IntegrityError, match="pro_bono_is_free"):
        await session.commit()


async def test_phone_is_unique(session: AsyncSession) -> None:
    session.add_all(
        [
            User(phone="+254700000001", role=UserRole.PLAYER),
            User(phone="+254700000001", role=UserRole.COACH),
        ]
    )
    with pytest.raises(IntegrityError):
        await session.commit()
