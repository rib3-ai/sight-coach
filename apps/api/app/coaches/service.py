"""Coach business rules (owner: Hope). Routers stay thin and call these.

Published checks for other modules:
- `ensure_coach_can_take_booking(session, service)`: bookings calls it before taking payment.
  Tier 0 coaches can have a profile and free services but cannot take paid bookings (10.1).
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.coaches.models import (
    AvailabilityRule,
    AvailabilitySlot,
    CoachCredential,
    CoachGame,
    CoachProfile,
    CoachService,
    Delivery,
    ReviewStatus,
    VerificationStatus,
)
from app.coaches.schemas import (
    AvailabilityIn,
    AvailabilityOut,
    AvailabilityRuleOut,
    AvailabilitySlotOut,
    CoachGameIn,
    CoachGameOut,
    CoachProfileBase,
    CoachProfileOut,
    CoachProfileUpdate,
    CoachServiceIn,
    CoachServiceOut,
    CredentialIn,
    CredentialOut,
)
from app.core.errors import AppError
from app.core.events import DomainEvent, OutboxPublisher
from app.core.models import Game
from app.users.models import User, UserStatus

MAX_ACTIVE_SERVICES = 30
MAX_PENDING_CREDENTIALS = 20
PAID_BOOKING_MIN_TIER = 1


def can_take_paid_bookings(profile: CoachProfile) -> bool:
    return (
        profile.verification_tier >= PAID_BOOKING_MIN_TIER
        and profile.verification_status != VerificationStatus.SUSPENDED
    )


# ---------------------------------------------------------------- profile


async def get_profile(
    session: AsyncSession, user_id: uuid.UUID, *, lock: bool = False
) -> CoachProfile | None:
    stmt = select(CoachProfile).where(CoachProfile.user_id == user_id)
    if lock:
        stmt = stmt.with_for_update()
    return await session.scalar(stmt)


async def require_profile(session: AsyncSession, user: User, *, lock: bool = False) -> CoachProfile:
    profile = await get_profile(session, user.id, lock=lock)
    if profile is None:
        raise AppError(
            404, "coach_profile_not_found", "Create your profile first (PATCH /coaches/me)"
        )
    return profile


async def _require_active_games(session: AsyncSession, game_ids: set[uuid.UUID]) -> None:
    if not game_ids:
        return
    found = set(await session.scalars(select(Game.id).where(Game.id.in_(game_ids), Game.is_active)))
    if found != game_ids:
        raise AppError(
            422,
            "unknown_game",
            "Game not found or not active",
            {"game_ids": sorted(str(g) for g in game_ids - found)},
        )


async def _active_services(session: AsyncSession, coach_id: uuid.UUID) -> list[CoachService]:
    return list(
        await session.scalars(
            select(CoachService).where(
                CoachService.coach_id == coach_id,
                CoachService.is_active,
                CoachService.deleted_at.is_(None),
            )
        )
    )


async def _replace_games(
    session: AsyncSession, profile: CoachProfile, games: list[CoachGameIn], is_new: bool
) -> None:
    new_ids = {g.game_id for g in games}
    await _require_active_games(session, new_ids)
    if not is_new:
        in_use = {s.game_id for s in await _active_services(session, profile.id)} - new_ids
        if in_use:
            raise AppError(
                409,
                "game_in_use",
                "Deactivate the services for a game before removing it",
                {"game_ids": sorted(str(g) for g in in_use)},
            )
        await session.execute(delete(CoachGame).where(CoachGame.coach_id == profile.id))
    session.add_all(CoachGame(coach_id=profile.id, **g.model_dump()) for g in games)


async def upsert_profile(
    session: AsyncSession, user: User, body: CoachProfileUpdate
) -> CoachProfile:
    changes = body.model_dump(exclude_unset=True, exclude={"games"})
    profile = await get_profile(session, user.id, lock=True)
    is_new = profile is None

    if profile is None:
        if not changes.get("display_name"):
            raise AppError(
                422, "display_name_required", "display_name is required to create a profile"
            )
        profile = CoachProfile(user_id=user.id, **changes)
        session.add(profile)
        await session.flush()  # assigns profile.id for the games below
    else:
        for field, value in changes.items():
            setattr(profile, field, value)

    online, in_person = profile.offers_online, profile.offers_in_person
    if not online and not in_person:
        raise AppError(422, "no_delivery_mode", "Offer online, in-person coaching or both")
    if not is_new:
        dropped = {Delivery.ONLINE} if not online else set()
        dropped |= {Delivery.IN_PERSON} if not in_person else set()
        if any(s.delivery in dropped for s in await _active_services(session, profile.id)):
            raise AppError(
                409,
                "active_services_conflict",
                "Deactivate services of that kind before you stop offering it",
            )

    if body.games is not None:
        await _replace_games(session, profile, body.games, is_new)

    try:
        await session.commit()
    except IntegrityError as exc:  # two first-PATCHes racing on the unique user_id
        await session.rollback()
        raise AppError(409, "profile_conflict", "Profile changed concurrently, retry") from exc
    return profile


async def build_availability(session: AsyncSession, coach_id: uuid.UUID) -> AvailabilityOut:
    rules = await session.scalars(
        select(AvailabilityRule)
        .where(AvailabilityRule.coach_id == coach_id)
        .order_by(AvailabilityRule.weekday, AvailabilityRule.start_time)
    )
    slots = await session.scalars(
        select(AvailabilitySlot)
        .where(AvailabilitySlot.coach_id == coach_id, AvailabilitySlot.ends_at > func.now())
        .order_by(AvailabilitySlot.starts_at)
    )
    return AvailabilityOut(
        rules=[AvailabilityRuleOut.model_validate(r) for r in rules],
        slots=[AvailabilitySlotOut.model_validate(s) for s in slots],
    )


async def build_profile_out(session: AsyncSession, profile: CoachProfile) -> CoachProfileOut:
    games = await session.scalars(
        select(CoachGame).where(CoachGame.coach_id == profile.id).order_by(CoachGame.created_at)
    )
    services = await session.scalars(
        select(CoachService)
        .where(CoachService.coach_id == profile.id, CoachService.deleted_at.is_(None))
        .order_by(CoachService.created_at)
    )
    credentials = await session.scalars(
        select(CoachCredential)
        .where(CoachCredential.coach_id == profile.id, CoachCredential.deleted_at.is_(None))
        .order_by(CoachCredential.created_at.desc())
    )
    base = {f: getattr(profile, f) for f in CoachProfileBase.model_fields}
    return CoachProfileOut(
        **base,
        can_take_paid_bookings=can_take_paid_bookings(profile),
        games=[CoachGameOut.model_validate(g) for g in games],
        services=[CoachServiceOut.model_validate(s) for s in services],
        credentials=[CredentialOut.model_validate(c) for c in credentials],
        availability=await build_availability(session, profile.id),
    )


# ---------------------------------------------------------------- services


async def create_service(session: AsyncSession, user: User, body: CoachServiceIn) -> CoachService:
    profile = await require_profile(session, user, lock=True)
    if body.delivery == Delivery.ONLINE and not profile.offers_online:
        raise AppError(422, "delivery_not_offered", "Your profile does not offer online coaching")
    if body.delivery == Delivery.IN_PERSON and not profile.offers_in_person:
        raise AppError(
            422, "delivery_not_offered", "Your profile does not offer in-person coaching"
        )
    has_game = await session.scalar(
        select(CoachGame.id).where(
            CoachGame.coach_id == profile.id, CoachGame.game_id == body.game_id
        )
    )
    if has_game is None:
        raise AppError(
            422, "game_not_in_profile", "Add this game to your profile before offering services"
        )
    if len(await _active_services(session, profile.id)) >= MAX_ACTIVE_SERVICES:
        raise AppError(
            409, "too_many_services", f"You can have at most {MAX_ACTIVE_SERVICES} services"
        )

    service = CoachService(coach_id=profile.id, **body.model_dump())
    session.add(service)
    await session.commit()
    return service


# ---------------------------------------------------------------- credentials


async def submit_credential(
    session: AsyncSession, user: User, body: CredentialIn
) -> CoachCredential:
    """Queues the credential for admin review and emits coach.verification_submitted."""
    profile = await require_profile(session, user, lock=True)
    if profile.verification_status == VerificationStatus.SUSPENDED:
        raise AppError(403, "coach_suspended", "Suspended coaches cannot submit credentials")
    pending = await session.scalar(
        select(func.count()).where(
            CoachCredential.coach_id == profile.id,
            CoachCredential.review_status == ReviewStatus.PENDING,
            CoachCredential.deleted_at.is_(None),
        )
    )
    if (pending or 0) >= MAX_PENDING_CREDENTIALS:
        raise AppError(
            409,
            "too_many_pending_credentials",
            "Wait for your pending credentials to be reviewed before adding more",
        )

    credential = CoachCredential(
        coach_id=profile.id,
        type=body.type,
        title=body.title,
        issuer=body.issuer,
        evidence_url=str(body.evidence_url) if body.evidence_url else None,
        credential_date=body.credential_date,
        review_status=ReviewStatus.PENDING,
    )
    session.add(credential)
    if profile.verification_status in (VerificationStatus.UNVERIFIED, VerificationStatus.REJECTED):
        profile.verification_status = VerificationStatus.PENDING
    await session.flush()
    await OutboxPublisher(session).publish(
        DomainEvent(
            name="coach.verification_submitted",
            payload={
                "coach_id": str(profile.id),
                "credential_id": str(credential.id),
                "credential_type": credential.type.value,
            },
        )
    )
    await session.commit()
    return credential


# ---------------------------------------------------------------- availability


async def replace_availability(
    session: AsyncSession, user: User, body: AvailabilityIn
) -> AvailabilityOut:
    """Replaces weekly rules and upcoming slots. Past slots are kept as history."""
    profile = await require_profile(session, user, lock=True)  # serialises concurrent replaces
    await session.execute(delete(AvailabilityRule).where(AvailabilityRule.coach_id == profile.id))
    await session.execute(
        delete(AvailabilitySlot).where(
            AvailabilitySlot.coach_id == profile.id,
            AvailabilitySlot.starts_at > datetime.now(UTC),
        )
    )
    session.add_all(AvailabilityRule(coach_id=profile.id, **r.model_dump()) for r in body.rules)
    session.add_all(AvailabilitySlot(coach_id=profile.id, **s.model_dump()) for s in body.slots)
    await session.commit()
    return await build_availability(session, profile.id)


# ---------------------------------------------------------------- published checks


async def ensure_coach_can_take_booking(
    session: AsyncSession, service: CoachService
) -> CoachProfile:
    """Raise unless this service can be booked right now. Called by the bookings module."""
    if not service.is_active or service.deleted_at is not None:
        raise AppError(409, "service_unavailable", "This service is no longer offered")
    row = (
        await session.execute(
            select(CoachProfile, User)
            .join(User, User.id == CoachProfile.user_id)
            .where(CoachProfile.id == service.coach_id)
        )
    ).one()
    profile, coach_user = row
    if coach_user.status != UserStatus.ACTIVE or coach_user.deleted_at is not None:
        raise AppError(409, "coach_unavailable", "This coach is not taking bookings")
    if profile.verification_status == VerificationStatus.SUSPENDED:
        raise AppError(409, "coach_unavailable", "This coach is not taking bookings")
    if service.price_minor > 0 and not can_take_paid_bookings(profile):
        raise AppError(
            403,
            "coach_not_verified",
            "This coach must be identity-verified before taking paid bookings",
        )
    return profile
