"""Shared platform tables: games catalogue, domain-event outbox, idempotency keys, AI runs."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, TimestampMixin, UUIDPkMixin


class Game(UUIDPkMixin, TimestampMixin, Base):
    """Game-agnostic from day one (pilot: EA Sports FC)."""

    __tablename__ = "games"

    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(default=True)


class DomainEventRecord(UUIDPkMixin, CreatedAtMixin, Base):
    """Table-backed outbox. Written in the same transaction as the change it describes."""

    __tablename__ = "domain_events"
    __table_args__ = (
        Index(
            "ix_domain_events_unpublished",
            "created_at",
            postgresql_where=text("published_at IS NULL"),
        ),
    )

    name: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[dict[str, Any]]
    published_at: Mapped[datetime | None]
    attempts: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str | None] = mapped_column(Text)


class IdempotencyKey(CreatedAtMixin, Base):
    """Stored responses for endpoints that create payments, payouts or refunds."""

    __tablename__ = "idempotency_keys"

    scope: Mapped[str] = mapped_column(String(64), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    request_hash: Mapped[str] = mapped_column(String(64))
    status_code: Mapped[int | None]
    response: Mapped[dict[str, Any] | None]


class AIRun(UUIDPkMixin, CreatedAtMixin, Base):
    """Written by Hope's services when one of Yasmin's AIService functions returns."""

    __tablename__ = "ai_runs"

    feature: Mapped[str] = mapped_column(String(64), index=True)
    input_ref: Mapped[str | None] = mapped_column(Text)
    output_ref: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(64))
    human_reviewed: Mapped[bool] = mapped_column(default=False)
