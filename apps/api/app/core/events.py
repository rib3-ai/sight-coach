"""Domain events (internal bus, table-backed outbox). See guide Section 4, "Interface contracts".

Modules talk through these events and published service interfaces, never each other's internals.
The outbox table arrives with DB schema v1.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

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
