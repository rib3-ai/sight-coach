"""Booking schemas (owner: Hope). Prices come from LedgerService.quote(), never the client."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.bookings.models import BookingStatus, SubmissionKind
from app.coaches.models import Delivery
from app.core.schemas import APIModel


class BookingCreate(BaseModel):
    service_id: uuid.UUID
    scheduled_start: datetime | None = Field(
        default=None, description="Required for timed services; packages schedule later"
    )
    venue: str | None = Field(default=None, max_length=500, description="In-person only")
    notes: str | None = Field(default=None, max_length=2000)


class BookingOut(APIModel):
    id: uuid.UUID
    player_id: uuid.UUID
    coach_id: uuid.UUID
    service_id: uuid.UUID
    status: BookingStatus
    scheduled_start: datetime | None
    scheduled_end: datetime | None
    delivery: Delivery
    venue_or_link: str | None
    notes: str | None
    price_minor: int
    currency: str
    platform_fee_minor: int
    coach_net_minor: int
    deposit_minor: int | None
    session_credits: int
    session_credits_used: int
    is_pro_bono: bool
    created_at: datetime


class BookingCancel(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class BookingReschedule(BaseModel):
    scheduled_start: datetime
    reason: str | None = Field(default=None, max_length=1000)


class EvidenceIn(BaseModel):
    kind: SubmissionKind
    url_or_file_ref: str = Field(
        max_length=1024, description="YouTube/Twitch/TikTok link, or the ref of a signed upload"
    )
    game_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)


class EvidenceOut(APIModel, EvidenceIn):
    id: uuid.UUID
    booking_id: uuid.UUID
    created_at: datetime
