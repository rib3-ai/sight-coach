"""Coach routes, search and the coach payout surface (owner: Hope). Guide Section 7.

Payout execution is Benjamin's (payments/payouts); these routes read and configure it.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.coaches import service
from app.coaches.models import Delivery
from app.coaches.schemas import (
    AvailabilityIn,
    AvailabilityOut,
    CoachProfileOut,
    CoachProfileUpdate,
    CoachPublicOut,
    CoachSearchResult,
    CoachServiceIn,
    CoachServiceOut,
    CoachSort,
    CredentialIn,
    CredentialOut,
    EarningsOut,
    PayoutMethodIn,
    PayoutMethodOut,
    PayoutOut,
)
from app.core.deps import CurrentCoach, SessionDep
from app.core.errors import Envelope, ok
from app.core.pagination import Pagination
from app.core.stubs import not_implemented

router = APIRouter(tags=["coaches"])


@router.get("/coaches/me")
async def get_my_coach_profile(
    session: SessionDep, user: CurrentCoach
) -> Envelope[CoachProfileOut]:
    profile = await service.require_profile(session, user)
    return ok(await service.build_profile_out(session, profile))


@router.patch("/coaches/me")
async def update_my_coach_profile(
    body: CoachProfileUpdate, session: SessionDep, user: CurrentCoach
) -> Envelope[CoachProfileOut]:
    """Creates the profile on first call (display_name required). `games` replaces the list."""
    profile = await service.upsert_profile(session, user, body)
    return ok(await service.build_profile_out(session, profile))


@router.post("/coaches/me/services", status_code=status.HTTP_201_CREATED)
async def create_service(
    body: CoachServiceIn, session: SessionDep, user: CurrentCoach
) -> Envelope[CoachServiceOut]:
    """The game must be on the coach's profile, and the delivery mode must be offered."""
    row = await service.create_service(session, user, body)
    return ok(CoachServiceOut.model_validate(row))


@router.post("/coaches/me/credentials", status_code=status.HTTP_201_CREATED)
async def submit_credential(
    body: CredentialIn, session: SessionDep, user: CurrentCoach
) -> Envelope[CredentialOut]:
    """Queues the credential for admin review. Emits coach.verification_submitted."""
    row = await service.submit_credential(session, user, body)
    return ok(CredentialOut.model_validate(row))


@router.post("/coaches/me/availability")
async def set_availability(
    body: AvailabilityIn, session: SessionDep, user: CurrentCoach
) -> Envelope[AvailabilityOut]:
    """Replaces weekly rules and upcoming one-off slots."""
    return ok(await service.replace_availability(session, user, body))


@router.get("/coaches/me/earnings", tags=["payouts"])
async def get_my_earnings(user: CurrentCoach) -> Envelope[list[EarningsOut]]:
    """One entry per currency."""
    not_implemented()


@router.post("/coaches/me/payout-method", tags=["payouts"])
async def set_payout_method(body: PayoutMethodIn, user: CurrentCoach) -> Envelope[PayoutMethodOut]:
    not_implemented()


@router.get("/payouts", tags=["payouts"])
async def list_my_payouts(user: CurrentCoach, page: Pagination) -> Envelope[list[PayoutOut]]:
    not_implemented()


@router.get("/coaches")
async def search_coaches(
    page: Pagination,
    game: Annotated[str | None, Query(description="Game slug, e.g. ea-sports-fc")] = None,
    role: str | None = None,
    min_price: Annotated[int | None, Query(ge=0, description="Minor units")] = None,
    max_price: Annotated[int | None, Query(ge=0, description="Minor units")] = None,
    delivery: Delivery | None = None,
    verified: bool | None = None,
    language: str | None = None,
    available_on: date | None = None,
    sort: CoachSort = CoachSort.RELEVANCE,
) -> Envelope[list[CoachSearchResult]]:
    """Public coach directory."""
    not_implemented()


@router.get("/coaches/{coach_id}")
async def get_coach(coach_id: uuid.UUID) -> Envelope[CoachPublicOut]:
    """Public coach profile."""
    not_implemented()
