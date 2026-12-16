"""Player business rules (owner: Hope). Routers stay thin and call these.

Under-18 rule (guide Sections 2 and 11): a player under 18 needs verified guardian consent
before booking. `ensure_player_can_book` is the published check; the bookings module calls it.
"""

import uuid
from datetime import date

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import age_on, kenya_today
from app.core.errors import AppError
from app.core.models import Game
from app.players.models import (
    CoachabilityProfile,
    PassportSource,
    PlayerGame,
    PlayerProfile,
    SkillsPassportEntry,
)
from app.players.schemas import (
    CoachabilityIn,
    CoachabilityOut,
    PassportEntryIn,
    PassportEntryOut,
    PlayerGameIn,
    PlayerGameOut,
    PlayerProfileOut,
    PlayerProfileUpdate,
    PlayerPublicOut,
)
from app.users.models import GuardianConsent, User, UserStatus

ADULT_AGE = 18


# ---------------------------------------------------------------- age and consent


def is_minor(date_of_birth: date | None, on: date | None = None) -> bool | None:
    """None when the date of birth is unknown."""
    if date_of_birth is None:
        return None
    return age_on(date_of_birth, on or kenya_today()) < ADULT_AGE


async def has_verified_guardian_consent(session: AsyncSession, user_id: uuid.UUID) -> bool:
    stmt = select(
        exists().where(
            GuardianConsent.player_user_id == user_id,
            GuardianConsent.verified_at.is_not(None),
        )
    )
    return bool(await session.scalar(stmt))


async def ensure_player_can_book(session: AsyncSession, user: User) -> PlayerProfile:
    """Raise unless this player may book. Called by the bookings module before payment."""
    profile = await require_profile(session, user)
    minor = is_minor(profile.date_of_birth)
    if minor is None:
        raise AppError(403, "date_of_birth_required", "Add your date of birth before booking")
    if minor and not await has_verified_guardian_consent(session, user.id):
        raise AppError(
            403,
            "guardian_consent_required",
            "Players under 18 need verified guardian consent before booking",
        )
    return profile


# ---------------------------------------------------------------- profile


async def get_profile(session: AsyncSession, user_id: uuid.UUID) -> PlayerProfile | None:
    return await session.scalar(select(PlayerProfile).where(PlayerProfile.user_id == user_id))


async def require_profile(session: AsyncSession, user: User) -> PlayerProfile:
    profile = await get_profile(session, user.id)
    if profile is None:
        raise AppError(
            404, "player_profile_not_found", "Create your profile first (PATCH /players/me)"
        )
    return profile


async def upsert_profile(
    session: AsyncSession, user: User, body: PlayerProfileUpdate
) -> PlayerProfile:
    changes = body.model_dump(exclude_unset=True)
    profile = await get_profile(session, user.id)

    if profile is None:
        if not changes.get("display_name"):
            raise AppError(
                422, "display_name_required", "display_name is required to create a profile"
            )
        profile = PlayerProfile(user_id=user.id, **changes)
        session.add(profile)
    else:
        if (
            "date_of_birth" in changes
            and profile.date_of_birth is not None
            and changes["date_of_birth"] != profile.date_of_birth
        ):
            raise AppError(
                409,
                "date_of_birth_locked",
                "Date of birth is already set. Contact support to correct it.",
            )
        for field, value in changes.items():
            setattr(profile, field, value)

    try:
        await session.commit()
    except IntegrityError as exc:  # two first-PATCHes racing on the unique user_id
        await session.rollback()
        raise AppError(409, "profile_conflict", "Profile changed concurrently, retry") from exc
    return profile


async def build_profile_out(session: AsyncSession, profile: PlayerProfile) -> PlayerProfileOut:
    games = await session.scalars(
        select(PlayerGame).where(PlayerGame.player_id == profile.id).order_by(PlayerGame.created_at)
    )
    entries = await session.scalars(
        select(SkillsPassportEntry)
        .where(
            SkillsPassportEntry.player_id == profile.id,
            SkillsPassportEntry.deleted_at.is_(None),
        )
        .order_by(SkillsPassportEntry.created_at.desc())
    )
    latest = await session.scalar(
        select(CoachabilityProfile)
        .where(CoachabilityProfile.player_id == profile.id)
        .order_by(CoachabilityProfile.created_at.desc())
        .limit(1)
    )
    minor = is_minor(profile.date_of_birth)
    consent = await has_verified_guardian_consent(session, profile.user_id)
    return PlayerProfileOut(
        id=profile.id,
        user_id=profile.user_id,
        display_name=profile.display_name,
        date_of_birth=profile.date_of_birth,
        county=profile.county,
        bio=profile.bio,
        is_free_agent=profile.is_free_agent,
        availability_notes=profile.availability_notes,
        is_minor=minor,
        guardian_consent_verified=consent,
        can_book=minor is False or (minor is True and consent),
        games=[PlayerGameOut.model_validate(g) for g in games],
        passport_entries=[PassportEntryOut.model_validate(e) for e in entries],
        latest_coachability=CoachabilityOut.model_validate(latest) if latest else None,
    )


# ---------------------------------------------------------------- games


async def _require_active_game(session: AsyncSession, game_id: uuid.UUID) -> None:
    game = await session.get(Game, game_id)
    if game is None or not game.is_active:
        raise AppError(422, "unknown_game", "Game not found or not active")


async def add_game(session: AsyncSession, user: User, body: PlayerGameIn) -> PlayerGame:
    profile = await require_profile(session, user)
    await _require_active_game(session, body.game_id)
    duplicate = await session.scalar(
        select(
            exists().where(
                PlayerGame.player_id == profile.id,
                PlayerGame.game_id == body.game_id,
                PlayerGame.platform == body.platform,
            )
        )
    )
    if duplicate:
        raise AppError(409, "game_already_added", "You already added this game on this platform")

    game = PlayerGame(player_id=profile.id, **body.model_dump())
    session.add(game)
    try:
        await session.commit()
    except IntegrityError as exc:  # concurrent duplicate
        await session.rollback()
        raise AppError(
            409, "game_already_added", "You already added this game on this platform"
        ) from exc
    return game


# ---------------------------------------------------------------- Skills Passport


async def add_passport_entry(
    session: AsyncSession, user: User, body: PassportEntryIn
) -> SkillsPassportEntry:
    """Always self-reported and unverified: players cannot self-verify (10.6)."""
    profile = await require_profile(session, user)
    if body.game_id is not None:
        await _require_active_game(session, body.game_id)
    entry = SkillsPassportEntry(
        player_id=profile.id,
        game_id=body.game_id,
        type=body.type,
        title=body.title,
        objective_level=body.objective_level,
        evidence_url=str(body.evidence_url) if body.evidence_url else None,
        source=PassportSource.SELF,
        verified_by=None,
        verified_at=None,
    )
    session.add(entry)
    await session.commit()
    return entry


# ---------------------------------------------------------------- coachability


async def submit_coachability(
    session: AsyncSession, user: User, body: CoachabilityIn
) -> CoachabilityProfile:
    """Each submission is kept as history; the profile shows the latest."""
    profile = await require_profile(session, user)
    row = CoachabilityProfile(
        player_id=profile.id, self_reported=True, assessed_by_coach_id=None, **body.model_dump()
    )
    session.add(row)
    await session.commit()
    return row


# ---------------------------------------------------------------- public view


async def build_public_out(session: AsyncSession, player_id: uuid.UUID) -> PlayerPublicOut:
    row = (
        await session.execute(
            select(PlayerProfile, User)
            .join(User, User.id == PlayerProfile.user_id)
            .where(
                PlayerProfile.id == player_id,
                User.deleted_at.is_(None),
                User.status == UserStatus.ACTIVE,
            )
        )
    ).one_or_none()
    if row is None:
        raise AppError(404, "player_not_found", "Player not found")
    profile, _ = row

    games = await session.scalars(
        select(PlayerGame).where(PlayerGame.player_id == profile.id).order_by(PlayerGame.created_at)
    )
    verified = await session.scalars(
        select(SkillsPassportEntry)
        .where(
            SkillsPassportEntry.player_id == profile.id,
            SkillsPassportEntry.deleted_at.is_(None),
            SkillsPassportEntry.source != PassportSource.SELF,
            SkillsPassportEntry.verified_at.is_not(None),
        )
        .order_by(SkillsPassportEntry.verified_at.desc())
    )
    # Minors: an unknown age is treated as a minor, so county stays hidden.
    hide_location = is_minor(profile.date_of_birth) is not False
    return PlayerPublicOut(
        id=profile.id,
        display_name=profile.display_name,
        county=None if hide_location else profile.county,
        is_free_agent=profile.is_free_agent,
        games=[PlayerGameOut.model_validate(g) for g in games],
        verified_passport_entries=[PassportEntryOut.model_validate(e) for e in verified],
    )
