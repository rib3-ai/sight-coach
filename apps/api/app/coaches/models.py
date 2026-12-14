"""Coach tables (guide Section 6 and 10.1): profiles, games, credentials, services, availability."""

import enum
import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import (
    Base,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPkMixin,
    currency_check,
    currency_column,
    str_enum,
)


class VerificationStatus(enum.StrEnum):
    UNVERIFIED = "unverified"
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class CredentialType(enum.StrEnum):
    CERTIFICATE = "certificate"
    TOURNAMENT = "tournament"
    TEAM_COACHED = "team_coached"
    PLAYER_COACHED = "player_coached"
    ARTICLE = "article"
    REFERENCE = "reference"


class ReviewStatus(enum.StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ServiceType(enum.StrEnum):
    DISCOVERY_CALL = "discovery_call"
    SINGLE_SESSION = "single_session"
    GAMEPLAY_REVIEW = "gameplay_review"
    WEEKLY_PACKAGE = "weekly_package"
    MONTHLY_SUBSCRIPTION = "monthly_subscription"
    PROGRAMME = "programme"
    TEAM_TRAINING = "team_training"


class Delivery(enum.StrEnum):
    ONLINE = "online"
    IN_PERSON = "in_person"


class CoachProfile(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "coach_profiles"
    __table_args__ = (
        CheckConstraint("verification_tier BETWEEN 0 AND 3", name="verification_tier_range"),
        Index("ix_coach_profiles_languages", "languages", postgresql_using="gin"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    display_name: Mapped[str] = mapped_column(String(80))
    headline: Mapped[str | None] = mapped_column(String(160))
    bio: Mapped[str | None] = mapped_column(Text)
    languages: Mapped[list[str]] = mapped_column(default=list)  # ISO codes: en, sw
    county: Mapped[str | None] = mapped_column(String(64), index=True)
    offers_online: Mapped[bool] = mapped_column(default=True)
    offers_in_person: Mapped[bool] = mapped_column(default=False)
    travel_radius_km: Mapped[int | None] = mapped_column(SmallInteger)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        str_enum(VerificationStatus), default=VerificationStatus.UNVERIFIED, index=True
    )
    # Tier 0 unverified, 1 identity, 2 experience, 3 community endorsed (Section 10.1).
    verification_tier: Mapped[int] = mapped_column(SmallInteger, default=0, index=True)


class CoachGame(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "coach_games"
    __table_args__ = (UniqueConstraint("coach_id", "game_id"),)

    coach_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("coach_profiles.id", ondelete="CASCADE"), index=True
    )
    game_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("games.id"), index=True)
    roles_coached: Mapped[list[str]] = mapped_column(default=list)
    highest_level: Mapped[str | None] = mapped_column(String(64))


class CoachCredential(UUIDPkMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "coach_credentials"

    coach_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("coach_profiles.id"), index=True)
    type: Mapped[CredentialType] = mapped_column(str_enum(CredentialType))
    title: Mapped[str] = mapped_column(String(200))
    issuer: Mapped[str | None] = mapped_column(String(200))
    evidence_url: Mapped[str | None] = mapped_column(String(1024))
    credential_date: Mapped[date | None]
    review_status: Mapped[ReviewStatus] = mapped_column(
        str_enum(ReviewStatus), default=ReviewStatus.PENDING, index=True
    )
    reviewed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None]
    review_notes: Mapped[str | None] = mapped_column(Text)


class CoachService(UUIDPkMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "coach_services"
    __table_args__ = (
        currency_check(),
        CheckConstraint("price_minor >= 0", name="price_non_negative"),
        CheckConstraint("is_pro_bono = false OR price_minor = 0", name="pro_bono_is_free"),
        CheckConstraint("session_count >= 1", name="session_count_positive"),
        CheckConstraint(
            "deposit_percent IS NULL OR deposit_percent BETWEEN 1 AND 100",
            name="deposit_percent_range",
        ),
        CheckConstraint("duration_min > 0", name="duration_positive"),
        Index("ix_coach_services_search", "game_id", "type", "delivery", "price_minor"),
    )

    coach_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("coach_profiles.id"), index=True)
    game_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("games.id"))
    type: Mapped[ServiceType] = mapped_column(str_enum(ServiceType))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    duration_min: Mapped[int] = mapped_column(SmallInteger)
    price_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = currency_column()
    session_count: Mapped[int] = mapped_column(SmallInteger, default=1)
    deposit_percent: Mapped[int | None] = mapped_column(SmallInteger)
    is_pro_bono: Mapped[bool] = mapped_column(default=False)
    delivery: Mapped[Delivery] = mapped_column(str_enum(Delivery))
    is_active: Mapped[bool] = mapped_column(default=True)


class AvailabilityRule(UUIDPkMixin, TimestampMixin, Base):
    """Recurring weekly availability (e.g. weekday evenings)."""

    __tablename__ = "availability_rules"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="end_after_start"),
        CheckConstraint("capacity >= 1", name="capacity_positive"),
    )

    coach_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("coach_profiles.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger)  # 0 = Monday
    start_time: Mapped[time]
    end_time: Mapped[time]
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Nairobi")
    capacity: Mapped[int] = mapped_column(SmallInteger, default=1)


class AvailabilitySlot(UUIDPkMixin, TimestampMixin, Base):
    """Exact-datetime availability (one-off slots or exceptions)."""

    __tablename__ = "availability_slots"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ends_after_starts"),
        CheckConstraint("capacity >= 0", name="capacity_non_negative"),
        Index("ix_availability_slots_coach_start", "coach_id", "starts_at"),
    )

    coach_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("coach_profiles.id", ondelete="CASCADE"))
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Nairobi")
    capacity: Mapped[int] = mapped_column(SmallInteger, default=1)
