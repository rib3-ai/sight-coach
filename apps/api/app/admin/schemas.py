"""Admin schemas (owner: Hope)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.coaches.models import VerificationStatus
from app.coaches.schemas import CredentialOut
from app.core.schemas import APIModel
from app.ledger.models import PaymentProviderName, PaymentStatus


class VerificationQueueItem(BaseModel):
    coach_id: uuid.UUID
    display_name: str
    verification_status: VerificationStatus
    verification_tier: int
    pending_credentials: list[CredentialOut]
    submitted_at: datetime


class CoachVerifyDecision(BaseModel):
    """A human admin decides; AI only prepares the checklist (Section 9)."""

    decision: Literal["approve", "reject"]
    tier: Literal[1, 2] | None = Field(default=None, description="Tier granted on approve")
    credential_ids: list[uuid.UUID] = []
    reason: str = Field(min_length=5, max_length=4000)


class AdminPaymentOut(APIModel):
    id: uuid.UUID
    booking_id: uuid.UUID
    provider: PaymentProviderName
    provider_reference: str | None
    amount_minor: int
    currency: str
    status: PaymentStatus
    created_at: datetime


class RefundApprove(BaseModel):
    reason: str = Field(min_length=5, max_length=4000, description="Required written reason")


class RefundOut(APIModel):
    id: uuid.UUID
    payment_id: uuid.UUID
    amount_minor: int
    currency: str
    status: str
    approved_by: uuid.UUID | None


class AuditLogOut(APIModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    action: str
    entity: str
    entity_id: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    ip: str | None
    created_at: datetime
