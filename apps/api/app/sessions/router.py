"""Session routes (owner: Hope). Guide Section 7."""

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentCoach, CurrentUser
from app.core.errors import Envelope
from app.core.stubs import not_implemented
from app.sessions.schemas import FeedbackIn, FeedbackOut, SessionComplete, SessionOut, SessionStart

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("/{booking_id}/start")
async def start_session(
    booking_id: uuid.UUID, body: SessionStart, user: CurrentCoach
) -> Envelope[SessionOut]:
    not_implemented()


@router.post("/{booking_id}/complete")
async def complete_session(
    booking_id: uuid.UUID, body: SessionComplete, user: CurrentCoach
) -> Envelope[SessionOut]:
    not_implemented()


@router.post("/{booking_id}/confirm")
async def confirm_session(booking_id: uuid.UUID, user: CurrentUser) -> Envelope[SessionOut]:
    """Player or coach confirms completion. Both confirmations (or the auto-confirm window)
    complete it and emit session.completed."""
    not_implemented()


@router.post("/{booking_id}/feedback", status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    booking_id: uuid.UUID, body: FeedbackIn, user: CurrentCoach
) -> Envelope[FeedbackOut]:
    """Coach's structured feedback to the player."""
    not_implemented()
