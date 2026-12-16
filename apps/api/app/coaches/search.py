"""Public coach directory: search with filters, and the public coach profile (owner: Hope).

Who appears: coaches whose account is active, who are not suspended, and who have at least
one active service matching the filters. Unverified coaches are listed (they can offer free
services), and `verified=true` narrows to identity-verified coaches.

Ratings: only published player-to-coach reviews count, and the average stays null until a
coach has MIN_REVIEWS_FOR_RATING of them, so the UI shows a "new" badge instead of 5.0.
"""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import Date, Select, and_, cast, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bookings.models import Booking, BookingStatus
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
    CoachGameOut,
    CoachProfileBase,
    CoachPublicOut,
    CoachSearchResult,
    CoachServiceOut,
    CoachSort,
    CredentialOut,
)
from app.coaches.service import PAID_BOOKING_MIN_TIER, build_availability
from app.core.dates import kenya_today
from app.core.errors import AppError
from app.core.models import Game
from app.core.pagination import PageParams
from app.reviews.models import Review, ReviewDirection, ReviewVisibility
from app.users.models import User, UserStatus

MIN_REVIEWS_FOR_RATING = 3
COMPLETED_BOOKING_STATUSES = (BookingStatus.COMPLETED, BookingStatus.SETTLED)


def _review_stats() -> Any:
    return (
        select(
            Booking.coach_id.label("coach_id"),
            func.count(Review.id).label("review_count"),
            func.avg(Review.rating_overall).label("rating_avg"),
        )
        .join(Booking, Booking.id == Review.booking_id)
        .where(
            Review.direction == ReviewDirection.PLAYER_TO_COACH,
            Review.status == ReviewVisibility.PUBLISHED,
        )
        .group_by(Booking.coach_id)
        .subquery("review_stats")
    )


def _booking_stats() -> Any:
    return (
        select(Booking.coach_id.label("coach_id"), func.count().label("completed"))
        .where(Booking.status.in_(COMPLETED_BOOKING_STATUSES))
        .group_by(Booking.coach_id)
        .subquery("booking_stats")
    )


def _visible_coach() -> Any:
    return and_(
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
        CoachProfile.verification_status != VerificationStatus.SUSPENDED,
    )


def _rating(review_count: int, rating_avg: Any) -> float | None:
    if review_count < MIN_REVIEWS_FOR_RATING or rating_avg is None:
        return None
    return round(float(rating_avg), 2)


def _check_filters(min_price: int | None, max_price: int | None, available_on: date | None) -> None:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise AppError(422, "invalid_price_range", "min_price cannot be above max_price")
    if available_on is not None and available_on < kenya_today():
        raise AppError(422, "available_on_in_past", "available_on cannot be in the past")


async def search_coaches(
    session: AsyncSession,
    page: PageParams,
    *,
    game: str | None = None,
    role: str | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    currency: str = "KES",
    delivery: Delivery | None = None,
    verified: bool | None = None,
    language: str | None = None,
    available_on: date | None = None,
    sort: CoachSort = CoachSort.RELEVANCE,
) -> tuple[list[CoachSearchResult], dict[str, Any]]:
    _check_filters(min_price, max_price, available_on)

    # Services that match the service-level filters, aggregated per coach.
    svc_where: list[Any] = [
        CoachService.is_active,
        CoachService.deleted_at.is_(None),
        Game.is_active,
    ]
    if game:
        svc_where.append(Game.slug == game)
    if delivery:
        svc_where.append(CoachService.delivery == delivery)
    if min_price is not None or max_price is not None:
        svc_where.append(CoachService.currency == currency)
        if min_price is not None:
            svc_where.append(CoachService.price_minor >= min_price)
        if max_price is not None:
            svc_where.append(CoachService.price_minor <= max_price)
    services = (
        select(
            CoachService.coach_id.label("coach_id"),
            func.min(CoachService.price_minor)
            .filter(CoachService.currency == currency)
            .label("from_price"),
        )
        .join(Game, Game.id == CoachService.game_id)
        .where(*svc_where)
        .group_by(CoachService.coach_id)
        .subquery("matching_services")
    )
    reviews = _review_stats()
    bookings = _booking_stats()
    review_count = func.coalesce(reviews.c.review_count, 0)
    completed = func.coalesce(bookings.c.completed, 0)
    has_rating = review_count >= MIN_REVIEWS_FOR_RATING  # true sorts before false (desc)

    where: list[Any] = [_visible_coach()]
    if verified:
        where += [
            CoachProfile.verification_status == VerificationStatus.VERIFIED,
            CoachProfile.verification_tier >= PAID_BOOKING_MIN_TIER,
        ]
    if language:
        where.append(CoachProfile.languages.contains([language.lower()]))
    if role:
        role_match = select(CoachGame.id).where(
            CoachGame.coach_id == CoachProfile.id,
            CoachGame.roles_coached.contains([role.strip().lower()]),
        )
        if game:
            role_match = role_match.join(Game, Game.id == CoachGame.game_id).where(
                Game.slug == game
            )
        where.append(exists(role_match))
    if available_on is not None:
        by_rule = select(AvailabilityRule.id).where(
            AvailabilityRule.coach_id == CoachProfile.id,
            AvailabilityRule.weekday == available_on.weekday(),
        )
        by_slot = select(AvailabilitySlot.id).where(
            AvailabilitySlot.coach_id == CoachProfile.id,
            AvailabilitySlot.capacity > 0,
            cast(func.timezone("Africa/Nairobi", AvailabilitySlot.starts_at), Date) == available_on,
        )
        where.append(exists(by_rule) | exists(by_slot))

    stmt: Select[Any] = (
        select(
            CoachProfile,
            services.c.from_price,
            review_count.label("review_count"),
            reviews.c.rating_avg,
            completed.label("completed"),
        )
        .join(services, services.c.coach_id == CoachProfile.id)
        .join(User, User.id == CoachProfile.user_id)
        .outerjoin(reviews, reviews.c.coach_id == CoachProfile.id)
        .outerjoin(bookings, bookings.c.coach_id == CoachProfile.id)
        .where(*where)
    )

    order: list[Any]
    if sort == CoachSort.PRICE_ASC:
        order = [services.c.from_price.asc().nulls_last()]
    elif sort == CoachSort.PRICE_DESC:
        order = [services.c.from_price.desc().nulls_last()]
    elif sort == CoachSort.RATING:
        order = [has_rating.desc(), reviews.c.rating_avg.desc().nulls_last(), review_count.desc()]
    else:  # relevance: most trusted first
        order = [CoachProfile.verification_tier.desc(), review_count.desc(), completed.desc()]
    stmt = stmt.order_by(*order, CoachProfile.created_at, CoachProfile.id)  # stable paging

    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = (await session.execute(stmt.limit(page.limit).offset(page.offset))).all()
    results = [
        CoachSearchResult(
            id=p.id,
            display_name=p.display_name,
            headline=p.headline,
            county=p.county,
            languages=p.languages,
            verification_status=p.verification_status,
            verification_tier=p.verification_tier,
            offers_online=p.offers_online,
            offers_in_person=p.offers_in_person,
            from_price_minor=from_price,
            currency=currency if from_price is not None else None,
            rating_avg=_rating(n_reviews, avg),
            review_count=n_reviews,
            verified_bookings_count=n_completed,
        )
        for p, from_price, n_reviews, avg, n_completed in rows
    ]
    return results, {"limit": page.limit, "offset": page.offset, "total": total or 0}


async def get_public_coach(session: AsyncSession, coach_id: uuid.UUID) -> CoachPublicOut:
    reviews = _review_stats()
    bookings = _booking_stats()
    row = (
        await session.execute(
            select(
                CoachProfile,
                func.coalesce(reviews.c.review_count, 0),
                reviews.c.rating_avg,
                func.coalesce(bookings.c.completed, 0),
            )
            .join(User, User.id == CoachProfile.user_id)
            .outerjoin(reviews, reviews.c.coach_id == CoachProfile.id)
            .outerjoin(bookings, bookings.c.coach_id == CoachProfile.id)
            .where(CoachProfile.id == coach_id, _visible_coach())
        )
    ).one_or_none()
    if row is None:
        raise AppError(404, "coach_not_found", "Coach not found")
    profile, n_reviews, avg, n_completed = row

    games = await session.scalars(
        select(CoachGame).where(CoachGame.coach_id == profile.id).order_by(CoachGame.created_at)
    )
    services = await session.scalars(
        select(CoachService)
        .join(Game, Game.id == CoachService.game_id)
        .where(
            CoachService.coach_id == profile.id,
            CoachService.is_active,
            CoachService.deleted_at.is_(None),
            Game.is_active,
        )
        .order_by(CoachService.price_minor, CoachService.created_at)
    )
    credentials = await session.scalars(
        select(CoachCredential)
        .where(
            CoachCredential.coach_id == profile.id,
            CoachCredential.review_status == ReviewStatus.APPROVED,
            CoachCredential.deleted_at.is_(None),
        )
        .order_by(CoachCredential.reviewed_at.desc())
    )
    return CoachPublicOut(
        **{f: getattr(profile, f) for f in CoachProfileBase.model_fields},
        games=[CoachGameOut.model_validate(g) for g in games],
        services=[CoachServiceOut.model_validate(s) for s in services],
        verified_credentials=[CredentialOut.model_validate(c) for c in credentials],
        availability=await build_availability(session, profile.id),
        rating_avg=_rating(n_reviews, avg),
        review_count=n_reviews,
        verified_bookings_count=n_completed,
    )
