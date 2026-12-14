"""Identity tables (guide Section 6): users and guardian consents."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, SoftDeleteMixin, TimestampMixin, UUIDPkMixin, str_enum


class UserRole(enum.StrEnum):
    PLAYER = "player"
    COACH = "coach"
    ADMIN = "admin"


class UserStatus(enum.StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"


class User(UUIDPkMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "users"

    phone: Mapped[str] = mapped_column(String(16), unique=True)  # E.164, e.g. +254712345678
    email: Mapped[str | None] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(str_enum(UserRole), index=True)
    status: Mapped[UserStatus] = mapped_column(str_enum(UserStatus), default=UserStatus.ACTIVE)
    locale: Mapped[str] = mapped_column(String(8), default="en")  # en | sw


class GuardianConsent(UUIDPkMixin, TimestampMixin, Base):
    """Required (verified) before an under-18 player can book (Section 11)."""

    __tablename__ = "guardian_consents"

    player_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    guardian_name: Mapped[str] = mapped_column(String(120))
    guardian_phone: Mapped[str] = mapped_column(String(16))
    consent_text_version: Mapped[str] = mapped_column(String(32))
    verified_at: Mapped[datetime | None]
    evidence_ref: Mapped[str | None] = mapped_column(String(512))
