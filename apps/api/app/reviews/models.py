"""Review table (guide Sections 6 and 10.3)."""

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, UUIDPkMixin, str_enum


class ReviewDirection(enum.StrEnum):
    PLAYER_TO_COACH = "player_to_coach"  # public
    COACH_TO_PLAYER = "coach_to_player"  # visible to other coaches only


class ReviewVisibility(enum.StrEnum):
    PUBLISHED = "published"
    HELD = "held"  # new reviews wait out the publish delay; flagged reviews stay held
    REMOVED = "removed"


class Review(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("booking_id", "direction"),
        CheckConstraint("rating_overall BETWEEN 1 AND 5", name="rating_range"),
        CheckConstraint("reviewer_id <> subject_id", name="no_self_review"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"))
    direction: Mapped[ReviewDirection] = mapped_column(str_enum(ReviewDirection))
    reviewer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    rating_overall: Mapped[int] = mapped_column(SmallInteger)
    # knowledge, feedback_quality, communication, value, results (validate with Kevo).
    criteria_ratings: Mapped[dict[str, Any]]
    text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ReviewVisibility] = mapped_column(
        str_enum(ReviewVisibility), default=ReviewVisibility.HELD, index=True
    )
    publish_after: Mapped[datetime | None]
    coach_reply: Mapped[str | None] = mapped_column(Text)
    coach_replied_at: Mapped[datetime | None]
    moderation_notes: Mapped[str | None] = mapped_column(Text)
