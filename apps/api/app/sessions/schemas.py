"""Session schemas (owner: Hope)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.core.schemas import APIModel, Score1to5


class SessionStart(BaseModel):
    check_in_code: str | None = Field(
        default=None,
        pattern=r"^\d{4,8}$",
        description="In-person: the code the player gives the coach",
    )


class SessionComplete(BaseModel):
    summary_notes: str | None = Field(default=None, max_length=8000)


class SessionOut(APIModel):
    id: uuid.UUID
    booking_id: uuid.UUID
    sequence: int
    started_at: datetime | None
    ended_at: datetime | None
    player_confirmed_at: datetime | None
    coach_confirmed_at: datetime | None
    checked_in_at: datetime | None
    summary_notes: str | None


class FeedbackIn(BaseModel):
    skill_area: str = Field(max_length=80)
    rating_1_to_5: Score1to5
    strengths: str | None = Field(default=None, max_length=4000)
    improvements: str | None = Field(default=None, max_length=4000)
    next_actions: str | None = Field(default=None, max_length=4000)


class FeedbackOut(APIModel, FeedbackIn):
    id: uuid.UUID
    session_id: uuid.UUID
    created_at: datetime
