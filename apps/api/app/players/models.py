"""Player tables (guide Section 6): profiles, games, Skills Passport, coachability."""

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, SoftDeleteMixin, TimestampMixin, UUIDPkMixin, str_enum


class PassportEntryType(enum.StrEnum):
    RESULT = "result"
    HIGHLIGHT = "highlight"
    ASSESSMENT = "assessment"
    CERTIFICATE = "certificate"


class PassportSource(enum.StrEnum):
    """Only coach- or organiser-sourced entries count towards a verified level (10.6)."""

    SELF = "self"
    COACH = "coach"
    ORGANISER = "organiser"


class ObjectiveLevel(enum.StrEnum):
    """Competitive objective taxonomy (Section 2)."""

    QUALIFIER = "qualifier"
    NATIONAL = "national"
    INTERNATIONAL = "international"


class PlayerProfile(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "player_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    display_name: Mapped[str] = mapped_column(String(80))
    date_of_birth: Mapped[date | None]
    county: Mapped[str | None] = mapped_column(String(64))
    bio: Mapped[str | None] = mapped_column(Text)
    is_free_agent: Mapped[bool] = mapped_column(default=False)
    availability_notes: Mapped[str | None] = mapped_column(Text)


class PlayerGame(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "player_games"
    __table_args__ = (UniqueConstraint("player_id", "game_id", "platform"),)

    player_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("player_profiles.id", ondelete="CASCADE"), index=True
    )
    game_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("games.id"), index=True)
    platform: Mapped[str] = mapped_column(String(32))
    in_game_id: Mapped[str | None] = mapped_column(String(64))
    rank: Mapped[str | None] = mapped_column(String(64))
    role_or_position: Mapped[str | None] = mapped_column(String(64))
    years_playing: Mapped[int | None] = mapped_column(SmallInteger)


class SkillsPassportEntry(UUIDPkMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "skills_passport_entries"
    __table_args__ = (
        CheckConstraint(
            "source <> 'self' OR verified_at IS NULL", name="self_entries_not_verified"
        ),
    )

    player_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("player_profiles.id"), index=True)
    game_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("games.id"))
    type: Mapped[PassportEntryType] = mapped_column(str_enum(PassportEntryType))
    title: Mapped[str] = mapped_column(String(200))
    objective_level: Mapped[ObjectiveLevel | None] = mapped_column(str_enum(ObjectiveLevel))
    evidence_url: Mapped[str | None] = mapped_column(String(1024))
    source: Mapped[PassportSource] = mapped_column(str_enum(PassportSource))
    verified_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None]


class CoachabilityProfile(UUIDPkMixin, TimestampMixin, Base):
    """Four factors from the coach interview, each scored 1-5."""

    __tablename__ = "coachability_profiles"
    __table_args__ = tuple(
        CheckConstraint(f"{c} BETWEEN 1 AND 5", name=f"{c}_range")
        for c in ("listen_score", "change_score", "passion_score", "availability_score")
    )

    player_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("player_profiles.id"), index=True)
    listen_score: Mapped[int] = mapped_column(SmallInteger)
    change_score: Mapped[int] = mapped_column(SmallInteger)
    passion_score: Mapped[int] = mapped_column(SmallInteger)
    availability_score: Mapped[int] = mapped_column(SmallInteger)
    self_reported: Mapped[bool]
    assessed_by_coach_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("coach_profiles.id"))
    notes: Mapped[str | None] = mapped_column(Text)
