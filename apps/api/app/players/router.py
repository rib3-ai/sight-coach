"""Player routes (owner: Hope). Guide Section 7. Business rules live in players/service.py."""

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentPlayer, CurrentUser, SessionDep
from app.core.errors import Envelope, ok
from app.players import service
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

router = APIRouter(prefix="/players", tags=["players"])


@router.get("/me")
async def get_my_profile(session: SessionDep, user: CurrentPlayer) -> Envelope[PlayerProfileOut]:
    profile = await service.require_profile(session, user)
    return ok(await service.build_profile_out(session, profile))


@router.patch("/me")
async def update_my_profile(
    body: PlayerProfileUpdate, session: SessionDep, user: CurrentPlayer
) -> Envelope[PlayerProfileOut]:
    """Creates the profile on first call (display_name required). date_of_birth is set once."""
    profile = await service.upsert_profile(session, user, body)
    return ok(await service.build_profile_out(session, profile))


@router.post("/me/games", status_code=status.HTTP_201_CREATED)
async def add_my_game(
    body: PlayerGameIn, session: SessionDep, user: CurrentPlayer
) -> Envelope[PlayerGameOut]:
    game = await service.add_game(session, user, body)
    return ok(PlayerGameOut.model_validate(game))


@router.post("/me/passport-entries", status_code=status.HTTP_201_CREATED)
async def add_passport_entry(
    body: PassportEntryIn, session: SessionDep, user: CurrentPlayer
) -> Envelope[PassportEntryOut]:
    """Self-reported entry. Only coach- or organiser-confirmed entries count as verified."""
    entry = await service.add_passport_entry(session, user, body)
    return ok(PassportEntryOut.model_validate(entry))


@router.post("/me/coachability", status_code=status.HTTP_201_CREATED)
async def submit_coachability(
    body: CoachabilityIn, session: SessionDep, user: CurrentPlayer
) -> Envelope[CoachabilityOut]:
    """Self-reported coachability questionnaire (four factors from the coach interview)."""
    row = await service.submit_coachability(session, user, body)
    return ok(CoachabilityOut.model_validate(row))


@router.get("/{player_id}")
async def get_player(
    player_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Envelope[PlayerPublicOut]:
    """Limited public view. Coaches see more only with the player's consent (Phase 2)."""
    return ok(await service.build_public_out(session, player_id))
