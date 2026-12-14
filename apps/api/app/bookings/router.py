"""Booking routes (owner: Hope). Guide Section 7."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.bookings.models import BookingStatus
from app.bookings.schemas import (
    BookingCancel,
    BookingCreate,
    BookingOut,
    BookingReschedule,
    EvidenceIn,
    EvidenceOut,
)
from app.core.deps import CurrentPlayer, CurrentUser
from app.core.errors import Envelope
from app.core.idempotency import Idempotency, idempotency
from app.core.pagination import Pagination
from app.core.stubs import not_implemented

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_booking(
    body: BookingCreate,
    user: CurrentPlayer,
    idem: Annotated[Idempotency, Depends(idempotency("booking.create"))],
) -> Envelope[BookingOut]:
    """Creates the booking in awaiting_payment with a quoted price. Emits booking.created."""
    not_implemented()


@router.get("")
async def list_my_bookings(
    user: CurrentUser, page: Pagination, status: BookingStatus | None = None
) -> Envelope[list[BookingOut]]:
    """The caller's bookings (as player or coach)."""
    not_implemented()


@router.get("/{booking_id}")
async def get_booking(booking_id: uuid.UUID, user: CurrentUser) -> Envelope[BookingOut]:
    not_implemented()


@router.post("/{booking_id}/cancel")
async def cancel_booking(
    booking_id: uuid.UUID, body: BookingCancel, user: CurrentUser
) -> Envelope[BookingOut]:
    not_implemented()


@router.post("/{booking_id}/reschedule")
async def reschedule_booking(
    booking_id: uuid.UUID, body: BookingReschedule, user: CurrentUser
) -> Envelope[BookingOut]:
    not_implemented()


@router.post("/{booking_id}/evidence", status_code=status.HTTP_201_CREATED)
async def submit_evidence(
    booking_id: uuid.UUID, body: EvidenceIn, user: CurrentUser
) -> Envelope[EvidenceOut]:
    """Gameplay link or uploaded file reference for the coach to review."""
    not_implemented()
