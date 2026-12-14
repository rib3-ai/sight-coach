"""Schemas for AI-assisted routes (owner: Hope). The AI functions themselves are Yasmin's
(`app/ai/`); Hope's routes call them and store each run in `ai_runs` (Section 9)."""

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.coaches.models import Delivery
from app.core.schemas import Currency, MinorAmount


class AIAssisted(BaseModel):
    ai_assisted: Literal[True] = True
    ai_run_id: uuid.UUID


class CoachRecommendationsIn(BaseModel):
    game_id: uuid.UUID
    role: str | None = None
    level: str | None = None
    goals: str | None = Field(default=None, max_length=2000)
    budget_max_minor: MinorAmount | None = None
    currency: Currency = "KES"
    delivery: Delivery | None = None
    language: str | None = None


class CoachRecommendation(BaseModel):
    coach_id: uuid.UUID
    score: float
    reason: str


class CoachRecommendationsOut(AIAssisted):
    recommendations: list[CoachRecommendation]


class ReviewDraftIn(BaseModel):
    booking_id: uuid.UUID
    coach_notes: str = Field(max_length=8000)
    gameplay_link: str | None = Field(default=None, max_length=1024)


class ReviewDraftOut(AIAssisted):
    strengths: list[str]
    mistakes: list[str]
    drills: list[str]


class EvidenceSummaryIn(BaseModel):
    coach_id: uuid.UUID


class ChecklistItem(BaseModel):
    claim: str
    supporting_evidence: str | None
    missing: str | None
    inconsistencies: str | None


class EvidenceSummaryOut(AIAssisted):
    checklist: list[ChecklistItem]
