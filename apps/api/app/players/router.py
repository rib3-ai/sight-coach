"""Player routes (owner: Hope). Guide Section 7."""

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentPlayer, CurrentUser
from app.core.errors import Envelope
from app.core.stubs import not_implemented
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
async def get_my_profile(user: CurrentPlayer) -> Envelope[PlayerProfileOut]:
    not_implemented()


@router.patch("/me")
async def update_my_profile(
    body: PlayerProfileUpdate, user: CurrentPlayer
) -> Envelope[PlayerProfileOut]:
    not_implemented()


@router.post("/me/games", status_code=status.HTTP_201_CREATED)
async def add_my_game(body: PlayerGameIn, user: CurrentPlayer) -> Envelope[PlayerGameOut]:
    not_implemented()


@router.post("/me/passport-entries", status_code=status.HTTP_201_CREATED)
async def add_passport_entry(
    body: PassportEntryIn, user: CurrentPlayer
) -> Envelope[PassportEntryOut]:
    not_implemented()


@router.post("/me/coachability", status_code=status.HTTP_201_CREATED)
async def submit_coachability(
    body: CoachabilityIn, user: CurrentPlayer
) -> Envelope[CoachabilityOut]:
    """Self-reported coachability questionnaire (four factors from the coach interview)."""
    not_implemented()


@router.get("/{player_id}")
async def get_player(player_id: uuid.UUID, user: CurrentUser) -> Envelope[PlayerPublicOut]:
    not_implemented()
