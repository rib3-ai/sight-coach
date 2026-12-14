"""Booking tables (guide Section 6): bookings and gameplay submissions."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.coaches.models import Delivery
from app.core.db import Base, TimestampMixin, UUIDPkMixin, currency_check, currency_column, str_enum


class BookingStatus(enum.StrEnum):
    REQUESTED = "requested"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SETTLED = "settled"
    CANCELLED = "cancelled"
    NO_SHOW_PLAYER = "no_show_player"
    NO_SHOW_COACH = "no_show_coach"
    DISPUTED = "disputed"
    REFUNDED = "refunded"


class SubmissionKind(enum.StrEnum):
    LINK = "link"
    UPLOAD = "upload"


class Booking(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        currency_check(),
        CheckConstraint(
            "price_minor = platform_fee_minor + coach_net_minor", name="price_split_balances"
        ),
        CheckConstraint(
            "price_minor >= 0 AND platform_fee_minor >= 0 AND coach_net_minor >= 0",
            name="amounts_non_negative",
        ),
        CheckConstraint(
            "deposit_minor IS NULL OR deposit_minor BETWEEN 0 AND price_minor",
            name="deposit_within_price",
        ),
        CheckConstraint(
            "session_credits_used BETWEEN 0 AND session_credits", name="credits_within_total"
        ),
        CheckConstraint(
            "scheduled_end IS NULL OR scheduled_end > scheduled_start", name="end_after_start"
        ),
        Index("ix_bookings_coach_start", "coach_id", "scheduled_start"),
    )

    player_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("player_profiles.id"), index=True)
    coach_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("coach_profiles.id"))
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("coach_services.id"), index=True)
    status: Mapped[BookingStatus] = mapped_column(
        str_enum(BookingStatus), default=BookingStatus.REQUESTED, index=True
    )
    scheduled_start: Mapped[datetime | None]
    scheduled_end: Mapped[datetime | None]
    delivery: Mapped[Delivery] = mapped_column(str_enum(Delivery))
    venue_or_link: Mapped[str | None] = mapped_column(String(1024))
    notes: Mapped[str | None] = mapped_column(Text)
    # Amounts come from LedgerService.quote(); never computed by the frontend.
    price_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = currency_column()
    platform_fee_minor: Mapped[int] = mapped_column(BigInteger)
    coach_net_minor: Mapped[int] = mapped_column(BigInteger)
    deposit_minor: Mapped[int | None] = mapped_column(BigInteger)  # in-person deposit plans
    session_credits: Mapped[int] = mapped_column(SmallInteger, default=1)  # weekly packages
    session_credits_used: Mapped[int] = mapped_column(SmallInteger, default=0)
    is_pro_bono: Mapped[bool] = mapped_column(default=False)


class GameplaySubmission(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "gameplay_submissions"

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    kind: Mapped[SubmissionKind] = mapped_column(str_enum(SubmissionKind))
    url_or_file_ref: Mapped[str] = mapped_column(String(1024))
    game_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("games.id"))
    notes: Mapped[str | None] = mapped_column(Text)
