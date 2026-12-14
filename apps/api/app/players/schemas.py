"""Player profile, games, Skills Passport and coachability schemas (owner: Hope)."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field, HttpUrl

from app.core.schemas import APIModel, Score1to5
from app.players.models import ObjectiveLevel, PassportEntryType, PassportSource


class PlayerProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    date_of_birth: date | None = None
    county: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=2000)
    is_free_agent: bool | None = None
    availability_notes: str | None = Field(default=None, max_length=1000)


class PlayerProfileOut(APIModel):
    id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    date_of_birth: date | None
    county: str | None
    bio: str | None
    is_free_agent: bool
    availability_notes: str | None
    is_minor: bool
    guardian_consent_verified: bool


class PlayerGameIn(BaseModel):
    game_id: uuid.UUID
    platform: str = Field(max_length=32)
    in_game_id: str | None = Field(default=None, max_length=64)
    rank: str | None = Field(default=None, max_length=64)
    role_or_position: str | None = Field(default=None, max_length=64)
    years_playing: int | None = Field(default=None, ge=0, le=60)


class PlayerGameOut(APIModel, PlayerGameIn):
    id: uuid.UUID


class PassportEntryIn(BaseModel):
    """Players add self-reported entries only; coaches and organisers confirm them."""

    type: PassportEntryType
    title: str = Field(max_length=200)
    game_id: uuid.UUID | None = None
    objective_level: ObjectiveLevel | None = None
    evidence_url: HttpUrl | None = None


class PassportEntryOut(APIModel):
    id: uuid.UUID
    type: PassportEntryType
    title: str
    game_id: uuid.UUID | None
    objective_level: ObjectiveLevel | None
    evidence_url: str | None
    source: PassportSource
    verified_at: datetime | None
    created_at: datetime


class CoachabilityIn(BaseModel):
    listen_score: Score1to5
    change_score: Score1to5
    passion_score: Score1to5
    availability_score: Score1to5
    notes: str | None = Field(default=None, max_length=2000)


class CoachabilityOut(APIModel):
    id: uuid.UUID
    listen_score: int
    change_score: int
    passion_score: int
    availability_score: int
    self_reported: bool
    assessed_by_coach_id: uuid.UUID | None
    created_at: datetime


class PlayerPublicOut(APIModel):
    """Limited public view. Coaches see more only with the player's consent."""

    id: uuid.UUID
    display_name: str
    county: str | None
    is_free_agent: bool
    games: list[PlayerGameOut]
    verified_passport_entries: list[PassportEntryOut]
