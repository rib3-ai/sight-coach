"""Admin routes (owner: Hope). Every action writes an audit log; money decisions need a
written reason. Guide Sections 7, 8.7 and 10."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.admin.schemas import (
    AdminPaymentOut,
    AuditLogOut,
    CoachVerifyDecision,
    RefundApprove,
    RefundOut,
    VerificationQueueItem,
)
from app.coaches.schemas import CoachProfileOut
from app.core.deps import CurrentAdmin
from app.core.errors import Envelope
from app.core.idempotency import Idempotency, idempotency
from app.core.pagination import Pagination
from app.core.stubs import not_implemented
from app.disputes.models import DisputeStatus
from app.disputes.schemas import DisputeOut, DisputeResolve
from app.ledger.models import PaymentStatus

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/verification-queue")
async def verification_queue(
    user: CurrentAdmin, page: Pagination
) -> Envelope[list[VerificationQueueItem]]:
    not_implemented()


@router.post("/coaches/{coach_id}/verify")
async def verify_coach(
    coach_id: uuid.UUID, body: CoachVerifyDecision, user: CurrentAdmin
) -> Envelope[CoachProfileOut]:
    not_implemented()


@router.get("/disputes")
async def list_disputes(
    user: CurrentAdmin, page: Pagination, status: DisputeStatus | None = None
) -> Envelope[list[DisputeOut]]:
    not_implemented()


@router.post("/disputes/{dispute_id}/resolve")
async def resolve_dispute(
    dispute_id: uuid.UUID,
    body: DisputeResolve,
    user: CurrentAdmin,
    idem: Annotated[Idempotency, Depends(idempotency("dispute.resolve"))],
) -> Envelope[DisputeOut]:
    """A refund resolution emits refund.requested; release lets the payout proceed."""
    not_implemented()


@router.get("/payments")
async def list_payments(
    user: CurrentAdmin, page: Pagination, status: PaymentStatus | None = None
) -> Envelope[list[AdminPaymentOut]]:
    not_implemented()


@router.post("/refunds/{refund_id}/approve")
async def approve_refund(
    refund_id: uuid.UUID,
    body: RefundApprove,
    user: CurrentAdmin,
    idem: Annotated[Idempotency, Depends(idempotency("refund.approve"))],
) -> Envelope[RefundOut]:
    """Emits refund.requested; Brian's collections module executes it with the provider."""
    not_implemented()


@router.get("/audit")
async def list_audit_logs(
    user: CurrentAdmin,
    page: Pagination,
    entity: str | None = None,
    entity_id: str | None = None,
    actor_id: uuid.UUID | None = None,
) -> Envelope[list[AuditLogOut]]:
    not_implemented()
