"""Coach profile, services, credentials, availability, search and earnings schemas (owner: Hope)."""

import enum
import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.coaches.models import (
    CredentialType,
    Delivery,
    ReviewStatus,
    ServiceType,
    VerificationStatus,
)
from app.core.dates import kenya_today
from app.core.schemas import APIModel, Currency, MinorAmount
from app.ledger.models import PayoutMethod, PayoutStatus

# MVP scope (guide Section 3): discovery calls, single sessions, gameplay reviews and weekly
# packages. Monthly subscriptions, programmes and team training are post-MVP.
MVP_SERVICE_TYPES = frozenset(
    {
        ServiceType.DISCOVERY_CALL,
        ServiceType.SINGLE_SESSION,
        ServiceType.GAMEPLAY_REVIEW,
        ServiceType.WEEKLY_PACKAGE,
    }
)
SINGLE_SESSION_TYPES = frozenset(
    {ServiceType.DISCOVERY_CALL, ServiceType.SINGLE_SESSION, ServiceType.GAMEPLAY_REVIEW}
)


MAX_LANGUAGES = 10
MAX_GAMES = 10
MAX_RULES = 50
MAX_SLOTS = 200
MAX_SLOT_HOURS = 24


def _valid_timezone(v: str) -> str:
    try:
        ZoneInfo(v)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("unknown timezone, use an IANA name like Africa/Nairobi") from exc
    return v


Timezone = Annotated[str, Field(max_length=64), AfterValidator(_valid_timezone)]
LanguageCode = Annotated[str, Field(pattern=r"^[a-z]{2,3}$", examples=["en", "sw"])]


def _https_only(v: HttpUrl | None) -> HttpUrl | None:
    if v is not None and v.scheme != "https":
        raise ValueError("evidence_url must use https")
    return v


class CoachGameIn(BaseModel):
    game_id: uuid.UUID
    roles_coached: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(
        default=[], max_length=20
    )
    highest_level: str | None = Field(default=None, max_length=64)

    @field_validator("roles_coached")
    @classmethod
    def _normalise_roles(cls, v: list[str]) -> list[str]:
        """Lowercase and dedupe, so the search `role` filter matches reliably."""
        return list(dict.fromkeys(r.strip().lower() for r in v))


class CoachGameOut(APIModel):
    game_id: uuid.UUID
    roles_coached: list[str]
    highest_level: str | None


class CoachProfileUpdate(BaseModel):
    """Partial update. The first PATCH creates the profile and must include display_name.

    `games`, when sent, replaces the coach's whole games list.
    """

    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    headline: str | None = Field(default=None, max_length=160)
    bio: str | None = Field(default=None, max_length=4000)
    languages: list[LanguageCode] | None = Field(default=None, max_length=MAX_LANGUAGES)
    county: str | None = Field(default=None, max_length=64)
    offers_online: bool | None = None
    offers_in_person: bool | None = None
    travel_radius_km: int | None = Field(default=None, ge=0, le=1000)
    games: list[CoachGameIn] | None = Field(default=None, max_length=MAX_GAMES)

    @field_validator("display_name", "headline", "county", mode="before")
    @classmethod
    def _strip(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

    @field_validator("languages")
    @classmethod
    def _dedupe_languages(cls, v: list[str] | None) -> list[str] | None:
        return list(dict.fromkeys(v)) if v is not None else None

    @model_validator(mode="after")
    def _checks(self) -> Self:
        for name in ("display_name", "languages", "offers_online", "offers_in_person", "games"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        if self.games is not None:
            ids = [g.game_id for g in self.games]
            if len(ids) != len(set(ids)):
                raise ValueError("each game can appear only once")
        return self


class CoachServiceIn(BaseModel):
    game_id: uuid.UUID
    type: ServiceType
    title: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    duration_min: int = Field(gt=0, le=600, description="Length of one session")
    price_minor: MinorAmount = Field(description="Total price the player pays, all sessions")
    currency: Currency = "KES"
    session_count: int = Field(default=1, ge=1, le=52)
    deposit_percent: int | None = Field(
        default=None, ge=1, le=100, description="In-person services only"
    )
    is_pro_bono: bool = False
    delivery: Delivery

    @model_validator(mode="after")
    def _rules(self) -> Self:
        if self.type not in MVP_SERVICE_TYPES:
            raise ValueError(f"{self.type.value} services are not available yet")
        if self.is_pro_bono and self.price_minor != 0:
            raise ValueError("pro bono services must have price_minor = 0")
        if (
            self.price_minor == 0
            and not self.is_pro_bono
            and self.type != ServiceType.DISCOVERY_CALL
        ):
            raise ValueError("only discovery calls or pro bono services can be free")
        if self.type in SINGLE_SESSION_TYPES and self.session_count != 1:
            raise ValueError(f"{self.type.value} must have session_count = 1")
        if self.type == ServiceType.WEEKLY_PACKAGE and self.session_count < 2:
            raise ValueError("weekly_package needs session_count of at least 2")
        if self.deposit_percent is not None:
            if self.delivery != Delivery.IN_PERSON:
                raise ValueError("deposits apply to in-person services only")
            if self.price_minor == 0:
                raise ValueError("free services cannot take a deposit")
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
    title: str = Field(min_length=2, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    evidence_url: Annotated[HttpUrl | None, AfterValidator(_https_only)] = None
    credential_date: date | None = None

    @field_validator("credential_date")
    @classmethod
    def _not_future(cls, v: date | None) -> date | None:
        if v is not None and v > kenya_today():
            raise ValueError("credential_date cannot be in the future")
        return v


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
    timezone: Timezone = "Africa/Nairobi"
    capacity: int = Field(default=1, ge=1, le=50)

    @model_validator(mode="after")
    def _order(self) -> Self:
        if self.start_time.tzinfo or self.end_time.tzinfo:
            raise ValueError("times are local to `timezone`; do not include an offset")
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time (no overnight rules)")
        return self


class AvailabilitySlotIn(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    timezone: Timezone = "Africa/Nairobi"
    capacity: int = Field(default=1, ge=0, le=50, description="0 blocks the time")

    @model_validator(mode="after")
    def _order(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        if self.starts_at <= datetime.now(UTC):
            raise ValueError("slots must start in the future")
        if self.ends_at - self.starts_at > timedelta(hours=MAX_SLOT_HOURS):
            raise ValueError(f"a slot can be at most {MAX_SLOT_HOURS} hours")
        return self


def _overlaps(spans: list[tuple[Any, Any]]) -> bool:
    spans = sorted(spans)
    return any(prev[1] > cur[0] for prev, cur in zip(spans, spans[1:], strict=False))


class AvailabilityIn(BaseModel):
    """Replaces the coach's availability (weekly rules plus one-off slots)."""

    rules: list[AvailabilityRuleIn] = Field(default=[], max_length=MAX_RULES)
    slots: list[AvailabilitySlotIn] = Field(default=[], max_length=MAX_SLOTS)

    @model_validator(mode="after")
    def _no_overlaps(self) -> Self:
        by_day: dict[tuple[int, str], list[tuple[time, time]]] = {}
        for r in self.rules:
            by_day.setdefault((r.weekday, r.timezone), []).append((r.start_time, r.end_time))
        if any(_overlaps(spans) for spans in by_day.values()):
            raise ValueError("weekly rules overlap on the same day")
        if _overlaps([(s.starts_at, s.ends_at) for s in self.slots]):
            raise ValueError("slots overlap")
        return self


class AvailabilityRuleOut(APIModel):
    weekday: int
    start_time: time
    end_time: time
    timezone: str
    capacity: int


class AvailabilitySlotOut(APIModel):
    starts_at: datetime
    ends_at: datetime
    timezone: str
    capacity: int


class AvailabilityOut(BaseModel):
    rules: list[AvailabilityRuleOut]
    slots: list[AvailabilitySlotOut] = Field(description="Upcoming slots only")


class CoachProfileBase(APIModel):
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


class CoachProfileOut(CoachProfileBase):
    """The coach's own full view, including services and credentials of every status."""

    can_take_paid_bookings: bool = Field(description="Needs verification tier 1 or higher")
    games: list[CoachGameOut]
    services: list[CoachServiceOut]
    credentials: list[CredentialOut]
    availability: AvailabilityOut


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


class CoachPublicOut(CoachProfileBase):
    """Public profile: active services, admin-approved credentials, upcoming availability."""

    games: list[CoachGameOut]
    services: list[CoachServiceOut]
    verified_credentials: list[CredentialOut]
    availability: AvailabilityOut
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
