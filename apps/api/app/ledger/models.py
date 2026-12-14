"""Money tables (guide Section 6). Hope owns the schema; Brian and Benjamin write money
movements only through LedgerService.

Double-entry: every ledger transaction's entries must balance (debits == credits, one
currency). Enforced by a deferred constraint trigger in the migration, plus tests.
Ledger entries are append-only (UPDATE/DELETE blocked by trigger).
"""

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import (
    Base,
    CreatedAtMixin,
    TimestampMixin,
    UUIDPkMixin,
    currency_check,
    currency_column,
    str_enum,
)

# ---------------------------------------------------------------- payments (money in)


class PaymentProviderName(enum.StrEnum):
    MPESA = "mpesa"
    PAYPAL = "paypal"
    CARD = "card"


class PaymentStatus(enum.StrEnum):
    INITIATED = "initiated"
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


class Payment(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        currency_check(),
        CheckConstraint("amount_minor > 0", name="amount_positive"),
        UniqueConstraint("provider", "provider_reference"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    provider: Mapped[PaymentProviderName] = mapped_column(str_enum(PaymentProviderName))
    provider_reference: Mapped[str | None] = mapped_column(String(128))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = currency_column()
    status: Mapped[PaymentStatus] = mapped_column(
        str_enum(PaymentStatus), default=PaymentStatus.INITIATED, index=True
    )
    raw_payload_ref: Mapped[str | None] = mapped_column(String(512))


class WebhookEvent(UUIDPkMixin, CreatedAtMixin, Base):
    """Replay protection: a provider event id is processed at most once."""

    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("provider", "event_id"),)

    provider: Mapped[str] = mapped_column(String(32))
    event_id: Mapped[str] = mapped_column(String(128))
    payload: Mapped[dict[str, Any]]
    signature_valid: Mapped[bool]
    processed_at: Mapped[datetime | None]


# ---------------------------------------------------------------- ledger


class LedgerOwnerType(enum.StrEnum):
    PLATFORM = "platform"
    COACH = "coach"
    PLAYER = "player"
    PROVIDER_CLEARING = "provider_clearing"


class LedgerAccountPurpose(enum.StrEnum):
    """Which balance an account holds (Section 8.3 money flow)."""

    HOLDING = "holding"  # platform: funds held for bookings until release
    REVENUE = "revenue"  # platform: earned fees
    PENDING = "pending"  # coach: earned, inside the dispute window
    AVAILABLE = "available"  # coach: releasable to payout
    CLEARING = "clearing"  # provider: money in transit with M-Pesa / PayPal / card
    WALLET = "wallet"  # player: refunds owed


class LedgerTransactionKind(enum.StrEnum):
    PAYMENT_RECEIVED = "payment_received"
    RELEASE = "release"
    PAYOUT = "payout"
    REFUND = "refund"
    ADJUSTMENT = "adjustment"


class EntryDirection(enum.StrEnum):
    DEBIT = "debit"
    CREDIT = "credit"


class LedgerAccount(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "ledger_accounts"
    __table_args__ = (
        currency_check(),
        UniqueConstraint(
            "owner_type", "owner_id", "purpose", "currency", postgresql_nulls_not_distinct=True
        ),
        CheckConstraint(
            "(owner_type = 'platform') = (owner_id IS NULL)", name="owner_id_matches_type"
        ),
    )

    owner_type: Mapped[LedgerOwnerType] = mapped_column(str_enum(LedgerOwnerType))
    owner_id: Mapped[uuid.UUID | None]  # coach_profiles.id / player_profiles.id; NULL = platform
    purpose: Mapped[LedgerAccountPurpose] = mapped_column(str_enum(LedgerAccountPurpose))
    currency: Mapped[str] = currency_column()


class LedgerTransaction(UUIDPkMixin, CreatedAtMixin, Base):
    __tablename__ = "ledger_transactions"

    kind: Mapped[LedgerTransactionKind] = mapped_column(str_enum(LedgerTransactionKind))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bookings.id"), index=True)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id"))
    payout_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payouts.id"))
    refund_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("refunds.id"))
    description: Mapped[str | None] = mapped_column(Text)


class LedgerEntry(UUIDPkMixin, CreatedAtMixin, Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        currency_check(),
        CheckConstraint("amount_minor > 0", name="amount_positive"),
    )

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ledger_transactions.id"), index=True
    )
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_accounts.id"), index=True)
    direction: Mapped[EntryDirection] = mapped_column(str_enum(EntryDirection))
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = currency_column()
    reason: Mapped[str | None] = mapped_column(String(200))


# ---------------------------------------------------------------- payouts and refunds


class PayoutMethod(enum.StrEnum):
    MPESA_B2C = "mpesa_b2c"
    PAYPAL_PAYOUT = "paypal_payout"
    BANK = "bank"


class PayoutStatus(enum.StrEnum):
    REQUESTED = "requested"
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Payout(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "payouts"
    __table_args__ = (
        currency_check(),
        CheckConstraint("amount_minor > 0", name="amount_positive"),
    )

    coach_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("coach_profiles.id"), index=True)
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = currency_column()
    method: Mapped[PayoutMethod] = mapped_column(str_enum(PayoutMethod))
    destination_masked: Mapped[str] = mapped_column(String(64))
    status: Mapped[PayoutStatus] = mapped_column(
        str_enum(PayoutStatus), default=PayoutStatus.REQUESTED, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    provider_reference: Mapped[str | None] = mapped_column(String(128))
    requested_at: Mapped[datetime]
    paid_at: Mapped[datetime | None]
    failure_reason: Mapped[str | None] = mapped_column(Text)


class RefundStatus(enum.StrEnum):
    REQUESTED = "requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class Refund(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "refunds"
    __table_args__ = (
        currency_check(),
        CheckConstraint("amount_minor > 0", name="amount_positive"),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("payments.id"), index=True)
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = currency_column()
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[RefundStatus] = mapped_column(
        str_enum(RefundStatus), default=RefundStatus.REQUESTED, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    initiated_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


# ---------------------------------------------------------------- invoices and receipts


class DocumentIssuer(enum.StrEnum):
    COACH = "coach"
    PLATFORM = "platform"


class Invoice(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "invoices"

    number: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    issuer: Mapped[DocumentIssuer] = mapped_column(str_enum(DocumentIssuer))
    line_items: Mapped[dict[str, Any]]
    tax_fields: Mapped[dict[str, Any] | None]
    pdf_ref: Mapped[str | None] = mapped_column(String(512))
    etims_status: Mapped[str | None] = mapped_column(String(32))  # post-MVP


class Receipt(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "receipts"

    number: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id"))
    issuer: Mapped[DocumentIssuer] = mapped_column(str_enum(DocumentIssuer))
    line_items: Mapped[dict[str, Any]]
    tax_fields: Mapped[dict[str, Any] | None]
    pdf_ref: Mapped[str | None] = mapped_column(String(512))
    etims_status: Mapped[str | None] = mapped_column(String(32))  # post-MVP
