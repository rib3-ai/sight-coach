"""Review routes (owner: Hope). Guide Sections 7 and 10.3."""

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentUser
from app.core.errors import Envelope
from app.core.pagination import Pagination
from app.core.stubs import not_implemented
from app.reviews.schemas import ReviewCreate, ReviewOut

router = APIRouter(tags=["reviews"])


@router.post("/bookings/{booking_id}/review", status_code=status.HTTP_201_CREATED)
async def submit_review(
    booking_id: uuid.UUID, body: ReviewCreate, user: CurrentUser
) -> Envelope[ReviewOut]:
    """Paid, completed bookings only; one review per booking per direction. Published after a
    short delay. Emits review.submitted."""
    not_implemented()


@router.get("/coaches/{coach_id}/reviews")
async def list_coach_reviews(coach_id: uuid.UUID, page: Pagination) -> Envelope[list[ReviewOut]]:
    """Published player reviews of a coach (public)."""
    not_implemented()
