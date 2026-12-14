"""Dispute routes (owner: Hope). Guide Sections 7 and 8.7."""

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentUser
from app.core.errors import Envelope
from app.core.stubs import not_implemented
from app.disputes.schemas import DisputeCreate, DisputeEvidenceIn, DisputeOut

router = APIRouter(tags=["disputes"])


@router.post("/bookings/{booking_id}/dispute", status_code=status.HTTP_201_CREATED)
async def open_dispute(
    booking_id: uuid.UUID, body: DisputeCreate, user: CurrentUser
) -> Envelope[DisputeOut]:
    """Within the dispute window only. Freezes the payout. Emits dispute.opened."""
    not_implemented()


@router.post("/disputes/{dispute_id}/evidence")
async def add_dispute_evidence(
    dispute_id: uuid.UUID, body: DisputeEvidenceIn, user: CurrentUser
) -> Envelope[DisputeOut]:
    not_implemented()


@router.get("/disputes/{dispute_id}")
async def get_dispute(dispute_id: uuid.UUID, user: CurrentUser) -> Envelope[DisputeOut]:
    not_implemented()
