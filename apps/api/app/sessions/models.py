"""Session tables (guide Section 6): sessions, structured feedback, progress milestones."""

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, UUIDPkMixin, str_enum


class MilestoneStatus(enum.StrEnum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    ACHIEVED = "achieved"
    MISSED = "missed"


class Session(UUIDPkMixin, TimestampMixin, Base):
    """One delivered session. A weekly package booking has several (sequence 1..N)."""

    __tablename__ = "sessions"
    __table_args__ = (
        UniqueConstraint("booking_id", "sequence"),
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ended_after_start"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    sequence: Mapped[int] = mapped_column(SmallInteger, default=1)
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    player_confirmed_at: Mapped[datetime | None]
    coach_confirmed_at: Mapped[datetime | None]
    # In-person check-in: the player gives this code to the coach (Section 10.4). Stored hashed.
    check_in_code_hash: Mapped[str | None] = mapped_column(String(128))
    checked_in_at: Mapped[datetime | None]
    summary_notes: Mapped[str | None] = mapped_column(Text)


class SessionFeedback(UUIDPkMixin, TimestampMixin, Base):
    """Coach-to-player structured feedback."""

    __tablename__ = "session_feedback"
    __table_args__ = (CheckConstraint("rating_1_to_5 BETWEEN 1 AND 5", name="rating_range"),)

    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sessions.id"), index=True)
    skill_area: Mapped[str] = mapped_column(String(80))
    rating_1_to_5: Mapped[int] = mapped_column(SmallInteger)
    strengths: Mapped[str | None] = mapped_column(Text)
    improvements: Mapped[str | None] = mapped_column(Text)
    next_actions: Mapped[str | None] = mapped_column(Text)


class ProgressMilestone(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "progress_milestones"

    # Programmes are post-MVP; milestones hang off a booking for now.
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    target_date: Mapped[date | None]
    status: Mapped[MilestoneStatus] = mapped_column(
        str_enum(MilestoneStatus), default=MilestoneStatus.PLANNED
    )
    evidence_ref: Mapped[str | None] = mapped_column(String(1024))
