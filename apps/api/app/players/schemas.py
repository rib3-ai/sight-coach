"""Player profile, games, Skills Passport and coachability schemas (owner: Hope)."""

import uuid
from datetime import date, datetime
from typing import Self

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator

from app.core.dates import kenya_today
from app.core.schemas import APIModel, Score1to5
from app.players.models import ObjectiveLevel, PassportEntryType, PassportSource

MAX_AGE_YEARS = 100


class PlayerProfileUpdate(BaseModel):
    """Partial update. The first PATCH creates the profile and must include display_name.

    date_of_birth can be set once by the player; changing it later needs an admin, so a
    minor cannot edit it to skip guardian consent.
    """

    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    date_of_birth: date | None = None
    county: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=2000)
    is_free_agent: bool | None = None
    availability_notes: str | None = Field(default=None, max_length=1000)

    @field_validator("display_name", "county", mode="before")
    @classmethod
    def _strip(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

    @field_validator("date_of_birth")
    @classmethod
    def _plausible_dob(cls, v: date | None) -> date | None:
        if v is None:
            return v
        today = kenya_today()
        if v > today:
            raise ValueError("date of birth cannot be in the future")
        if v.year < today.year - MAX_AGE_YEARS:
            raise ValueError("date of birth is not plausible")
        return v

    @model_validator(mode="after")
    def _no_null_for_required(self) -> Self:
        for name in ("display_name", "is_free_agent"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class PlayerGameIn(BaseModel):
    game_id: uuid.UUID
    platform: str = Field(min_length=1, max_length=32, examples=["playstation", "xbox", "pc"])
    in_game_id: str | None = Field(default=None, max_length=64)
    rank: str | None = Field(default=None, max_length=64)
    role_or_position: str | None = Field(default=None, max_length=64)
    years_playing: int | None = Field(default=None, ge=0, le=60)

    @field_validator("platform", mode="before")
    @classmethod
    def _normalise_platform(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v


class PlayerGameOut(APIModel):
    id: uuid.UUID
    game_id: uuid.UUID
    platform: str
    in_game_id: str | None
    rank: str | None
    role_or_position: str | None
    years_playing: int | None


class PassportEntryIn(BaseModel):
    """Players add self-reported entries only; coaches and organisers confirm them (10.6)."""

    type: PassportEntryType
    title: str = Field(min_length=2, max_length=200)
    game_id: uuid.UUID | None = None
    objective_level: ObjectiveLevel | None = None
    evidence_url: HttpUrl | None = Field(
        default=None, description="https link, e.g. YouTube, Twitch or TikTok"
    )

    @field_validator("evidence_url")
    @classmethod
    def _https_only(cls, v: HttpUrl | None) -> HttpUrl | None:
        if v is not None and v.scheme != "https":
            raise ValueError("evidence_url must use https")
        return v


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


class PlayerProfileOut(APIModel):
    """The player's own full view."""

    id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    date_of_birth: date | None
    county: str | None
    bio: str | None
    is_free_agent: bool
    availability_notes: str | None
    is_minor: bool | None = Field(description="null until date_of_birth is set")
    guardian_consent_verified: bool
    can_book: bool = Field(
        description="false until date_of_birth is set, and for minors "
        "until guardian consent is verified"
    )
    games: list[PlayerGameOut]
    passport_entries: list[PassportEntryOut]
    latest_coachability: CoachabilityOut | None


class PlayerPublicOut(APIModel):
    """Limited public view. Coaches see more only with the player's consent.

    county is hidden for minors.
    """

    id: uuid.UUID
    display_name: str
    county: str | None
    is_free_agent: bool
    games: list[PlayerGameOut]
    verified_passport_entries: list[PassportEntryOut]
