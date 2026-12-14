"""Domain events (internal bus, table-backed outbox). See guide Section 4, "Interface contracts".

Modules talk through these events and published service interfaces, never each other's internals.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import DomainEventRecord

EventName = Literal[
    "booking.created",
    "payment.succeeded",
    "payment.failed",
    "session.completed",
    "payout.requested",
    "payout.paid",
    "refund.requested",
    "dispute.opened",
    "review.submitted",
    "coach.verification_submitted",
]


class DomainEvent(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    name: EventName
    payload: dict[str, Any]
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EventPublisher(Protocol):
    async def publish(self, event: DomainEvent) -> None:
        """Write the event to the outbox in the caller's transaction."""
        ...


class OutboxPublisher:
    """EventPublisher backed by the `domain_events` table.

    The event row is written in the caller's transaction, so it exists only if the change it
    describes commits. A dispatcher worker (Phase 2, after the job-queue decision) delivers
    unpublished rows to subscribers and sets `published_at`.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def publish(self, event: DomainEvent) -> None:
        self._session.add(
            DomainEventRecord(
                id=event.id,
                name=event.name,
                payload=event.model_dump(mode="json")["payload"],
                created_at=event.occurred_at,
            )
        )
        await self._session.flush()
