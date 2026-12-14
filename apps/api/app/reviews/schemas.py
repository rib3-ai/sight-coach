"""Review schemas (owner: Hope). Criteria to be validated with Kevo (decision #8)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.core.schemas import APIModel, Score1to5
from app.reviews.models import ReviewDirection, ReviewVisibility


class CriteriaRatings(BaseModel):
    knowledge: Score1to5
    feedback_quality: Score1to5
    communication: Score1to5
    value: Score1to5
    results: Score1to5


class ReviewCreate(BaseModel):
    rating_overall: Score1to5
    criteria_ratings: CriteriaRatings
    text: str | None = Field(default=None, max_length=4000)


class ReviewOut(APIModel):
    id: uuid.UUID
    booking_id: uuid.UUID
    direction: ReviewDirection
    rating_overall: int
    criteria_ratings: CriteriaRatings
    text: str | None
    status: ReviewVisibility
    coach_reply: str | None
    created_at: datetime
