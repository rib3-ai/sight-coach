"""Coach profile, services, credentials, availability, search and earnings schemas (owner: Hope)."""

import enum
import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, Field, HttpUrl, model_validator

from app.coaches.models import (
    CredentialType,
    Delivery,
    ReviewStatus,
    ServiceType,
    VerificationStatus,
)
from app.core.schemas import APIModel, Currency, MinorAmount
from app.ledger.models import PayoutMethod, PayoutStatus


class CoachProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    headline: str | None = Field(default=None, max_length=160)
    bio: str | None = Field(default=None, max_length=4000)
    languages: list[str] | None = None
    county: str | None = Field(default=None, max_length=64)
    offers_online: bool | None = None
    offers_in_person: bool | None = None
    travel_radius_km: int | None = Field(default=None, ge=0, le=1000)


class CoachGameOut(APIModel):
    game_id: uuid.UUID
    roles_coached: list[str]
    highest_level: str | None


class CoachProfileOut(APIModel):
    id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    headline: str | None
    bio: str | None
    languages: list[str]
    county: str | None
    offers_online: bool
    offers_in_person: bool
    travel_radius_km: int | None
    verification_status: VerificationStatus
    verification_tier: int


class CoachServiceIn(BaseModel):
    game_id: uuid.UUID
    type: ServiceType
    title: str = Field(max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    duration_min: int = Field(gt=0, le=600)
    price_minor: MinorAmount
    currency: Currency = "KES"
    session_count: int = Field(default=1, ge=1, le=52)
    deposit_percent: int | None = Field(default=None, ge=1, le=100)
    is_pro_bono: bool = False
    delivery: Delivery

    @model_validator(mode="after")
    def _pro_bono_is_free(self) -> "CoachServiceIn":
        if self.is_pro_bono and self.price_minor != 0:
            raise ValueError("pro bono services must have price_minor = 0")
        return self


class CoachServiceOut(APIModel):
    id: uuid.UUID
    game_id: uuid.UUID
    type: ServiceType
    title: str
    description: str | None
    duration_min: int
    price_minor: int
    currency: str
    session_count: int
    deposit_percent: int | None
    is_pro_bono: bool
    delivery: Delivery
    is_active: bool


class CredentialIn(BaseModel):
    type: CredentialType
    title: str = Field(max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    evidence_url: HttpUrl | None = None
    credential_date: date | None = None


class CredentialOut(APIModel):
    id: uuid.UUID
    type: CredentialType
    title: str
    issuer: str | None
    evidence_url: str | None
    credential_date: date | None
    review_status: ReviewStatus
    reviewed_at: datetime | None


class AvailabilityRuleIn(BaseModel):
    weekday: int = Field(ge=0, le=6, description="0 = Monday")
    start_time: time
    end_time: time
    timezone: str = "Africa/Nairobi"
    capacity: int = Field(default=1, ge=1)


class AvailabilitySlotIn(BaseModel):
    starts_at: datetime
    ends_at: datetime
    timezone: str = "Africa/Nairobi"
    capacity: int = Field(default=1, ge=0, description="0 blocks the time")


class AvailabilityIn(BaseModel):
    """Replaces the coach's availability (weekly rules plus one-off slots)."""

    rules: list[AvailabilityRuleIn] = []
    slots: list[AvailabilitySlotIn] = []


class AvailabilityOut(BaseModel):
    rules: list[AvailabilityRuleIn]
    slots: list[AvailabilitySlotIn]


class CoachSort(enum.StrEnum):
    RELEVANCE = "relevance"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    RATING = "rating"


class CoachSearchResult(APIModel):
    id: uuid.UUID
    display_name: str
    headline: str | None
    county: str | None
    languages: list[str]
    verification_status: VerificationStatus
    verification_tier: int
    offers_online: bool
    offers_in_person: bool
    from_price_minor: int | None
    currency: str | None
    rating_avg: float | None = Field(description="Null while the coach has too few reviews")
    review_count: int
    verified_bookings_count: int


class CoachPublicOut(CoachProfileOut):
    games: list[CoachGameOut]
    services: list[CoachServiceOut]
    verified_credentials: list[CredentialOut]
    rating_avg: float | None
    review_count: int
    verified_bookings_count: int


class EarningsOut(BaseModel):
    currency: str
    pending_minor: int = Field(description="Earned, inside the dispute window")
    available_minor: int = Field(description="Releasable to payout")
    paid_out_minor: int
    platform_fees_minor: int


class PayoutMethodIn(BaseModel):
    method: PayoutMethod
    destination: str = Field(
        max_length=320, description="M-Pesa phone (E.164) or PayPal email, depending on method"
    )


class PayoutMethodOut(BaseModel):
    method: PayoutMethod
    destination_masked: str


class PayoutOut(APIModel):
    id: uuid.UUID
    amount_minor: int
    currency: str
    method: PayoutMethod
    destination_masked: str
    status: PayoutStatus
    requested_at: datetime
    paid_at: datetime | None
    failure_reason: str | None
