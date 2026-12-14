"""Dispute schemas (owner: Hope)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.core.schemas import APIModel, MinorAmount
from app.disputes.models import DisputeResolution, DisputeStatus


class DisputeCreate(BaseModel):
    reason: str = Field(min_length=10, max_length=4000)
    evidence_refs: list[str] = Field(default=[], max_length=20)


class DisputeEvidenceIn(BaseModel):
    evidence_refs: list[str] = Field(min_length=1, max_length=20)
    note: str | None = Field(default=None, max_length=4000)


class DisputeOut(APIModel):
    id: uuid.UUID
    booking_id: uuid.UUID
    opened_by: uuid.UUID
    reason: str
    evidence_refs: list[str]
    status: DisputeStatus
    resolution: DisputeResolution | None
    resolution_notes: str | None
    resolved_at: datetime | None
    created_at: datetime


class DisputeResolve(BaseModel):
    resolution: DisputeResolution
    reason: str = Field(min_length=10, max_length=4000, description="Required written reason")
    refund_amount_minor: MinorAmount | None = Field(
        default=None, description="Required for partial_refund"
    )
