"""AI-assisted routes (owner: Hope). AI assists; humans decide. Never certifies, never moves
money (Section 9). Outputs are labelled, stored in ai_runs and overridable."""

from fastapi import APIRouter

from app.assist.schemas import (
    CoachRecommendationsIn,
    CoachRecommendationsOut,
    EvidenceSummaryIn,
    EvidenceSummaryOut,
    ReviewDraftIn,
    ReviewDraftOut,
)
from app.core.deps import CurrentAdmin, CurrentCoach, CurrentPlayer
from app.core.errors import Envelope
from app.core.stubs import not_implemented

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/coach-recommendations")
async def coach_recommendations(
    body: CoachRecommendationsIn, user: CurrentPlayer
) -> Envelope[CoachRecommendationsOut]:
    """The player chooses; recommendations only rank."""
    not_implemented()


@router.post("/review-draft")
async def review_draft(body: ReviewDraftIn, user: CurrentCoach) -> Envelope[ReviewDraftOut]:
    """Structured feedback draft from the coach's notes. The coach edits before sending."""
    not_implemented()


@router.post("/evidence-summary")
async def evidence_summary(
    body: EvidenceSummaryIn, user: CurrentAdmin
) -> Envelope[EvidenceSummaryOut]:
    """Verification checklist for the admin. The admin decides."""
    not_implemented()
