"""LedgerService: the only place balances are written (guide Sections 4, 6 and 8).

Rules: integer minor units, explicit currency, every transaction's entries balance
(debits == credits), idempotency keys on every money-moving call.
"""

import uuid
from typing import Protocol

from pydantic import BaseModel


class Quote(BaseModel):
    price_minor: int
    platform_fee_minor: int
    coach_net_minor: int
    currency: str


class LedgerService(Protocol):
    async def quote(self, service_id: uuid.UUID) -> Quote:
        """Price, platform fee and coach net for a service (fee rules from payments/billing)."""
        ...

    async def record_payment_received(
        self, booking_id: uuid.UUID, payment_id: uuid.UUID, idempotency_key: str
    ) -> uuid.UUID:
        """Move funds into the platform holding balance for the booking. Returns transaction id."""
        ...

    async def release_to_coach(self, booking_id: uuid.UUID, idempotency_key: str) -> uuid.UUID:
        """After completion and the dispute window: coach net to available, fee to revenue."""
        ...

    async def record_payout(self, payout_id: uuid.UUID, idempotency_key: str) -> uuid.UUID:
        """Debit the coach's available balance for a paid payout."""
        ...

    async def record_refund(self, refund_id: uuid.UUID, idempotency_key: str) -> uuid.UUID:
        """Reverse held funds back to the player for an approved refund."""
        ...
