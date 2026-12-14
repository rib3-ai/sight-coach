"""Ledger rules from guide Sections 6 and 8.10: every transaction balances, one currency,
entries are append-only."""

import uuid

import pytest
from sqlalchemy import delete, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.models import AuditLog
from app.ledger.models import (
    EntryDirection,
    LedgerAccount,
    LedgerAccountPurpose,
    LedgerEntry,
    LedgerOwnerType,
    LedgerTransaction,
    LedgerTransactionKind,
)


async def _accounts(session: AsyncSession, currency: str = "KES") -> tuple[uuid.UUID, uuid.UUID]:
    clearing = LedgerAccount(
        owner_type=LedgerOwnerType.PROVIDER_CLEARING,
        owner_id=uuid.uuid4(),
        purpose=LedgerAccountPurpose.CLEARING,
        currency=currency,
    )
    coach = LedgerAccount(
        owner_type=LedgerOwnerType.COACH,
        owner_id=uuid.uuid4(),
        purpose=LedgerAccountPurpose.PENDING,
        currency=currency,
    )
    session.add_all([clearing, coach])
    await session.flush()
    return clearing.id, coach.id


def _txn() -> LedgerTransaction:
    return LedgerTransaction(
        kind=LedgerTransactionKind.PAYMENT_RECEIVED, idempotency_key=f"test-{uuid.uuid4()}"
    )


def _entry(
    txn: LedgerTransaction,
    account: uuid.UUID,
    direction: EntryDirection,
    amount: int,
    currency: str = "KES",
) -> LedgerEntry:
    return LedgerEntry(
        transaction_id=txn.id,
        account_id=account,
        direction=direction,
        amount_minor=amount,
        currency=currency,
    )


async def test_balanced_transaction_commits(session: AsyncSession) -> None:
    debit_acc, credit_acc = await _accounts(session)
    txn = _txn()
    session.add(txn)
    await session.flush()
    session.add_all(
        [
            _entry(txn, debit_acc, EntryDirection.DEBIT, 150_000),
            _entry(txn, credit_acc, EntryDirection.CREDIT, 150_000),
        ]
    )
    await session.commit()


async def test_unbalanced_transaction_rejected_at_commit(session: AsyncSession) -> None:
    debit_acc, credit_acc = await _accounts(session)
    txn = _txn()
    session.add(txn)
    await session.flush()
    session.add_all(
        [
            _entry(txn, debit_acc, EntryDirection.DEBIT, 150_000),
            _entry(txn, credit_acc, EntryDirection.CREDIT, 149_999),
        ]
    )
    with pytest.raises(IntegrityError, match="not balanced"):
        await session.commit()


async def test_single_entry_transaction_rejected(session: AsyncSession) -> None:
    debit_acc, _ = await _accounts(session)
    txn = _txn()
    session.add(txn)
    await session.flush()
    session.add(_entry(txn, debit_acc, EntryDirection.DEBIT, 1_000))
    with pytest.raises(IntegrityError, match="not balanced"):
        await session.commit()


async def test_entry_currency_must_match_account(session: AsyncSession) -> None:
    debit_acc, credit_acc = await _accounts(session, currency="KES")
    txn = _txn()
    session.add(txn)
    await session.flush()
    session.add_all(
        [
            _entry(txn, debit_acc, EntryDirection.DEBIT, 1_000, currency="USD"),
            _entry(txn, credit_acc, EntryDirection.CREDIT, 1_000, currency="USD"),
        ]
    )
    with pytest.raises(IntegrityError, match="not balanced"):
        await session.commit()


async def test_ledger_entries_are_append_only(session: AsyncSession) -> None:
    debit_acc, credit_acc = await _accounts(session)
    txn = _txn()
    session.add(txn)
    await session.flush()
    session.add_all(
        [
            _entry(txn, debit_acc, EntryDirection.DEBIT, 500),
            _entry(txn, credit_acc, EntryDirection.CREDIT, 500),
        ]
    )
    await session.commit()
    txn_id = txn.id  # read before rollback expires the object

    with pytest.raises(DBAPIError, match="append-only"):
        await session.execute(
            update(LedgerEntry).where(LedgerEntry.transaction_id == txn_id).values(amount_minor=1)
        )
    await session.rollback()
    with pytest.raises(DBAPIError, match="append-only"):
        await session.execute(delete(LedgerTransaction).where(LedgerTransaction.id == txn_id))


async def test_audit_logs_are_append_only(session: AsyncSession) -> None:
    log = AuditLog(action="coach.verify", entity="coach_profile", entity_id="x")
    session.add(log)
    await session.commit()
    with pytest.raises(DBAPIError, match="append-only"):
        await session.execute(delete(AuditLog).where(AuditLog.id == log.id))


async def test_one_platform_account_per_purpose_and_currency(session: AsyncSession) -> None:
    session.add_all(
        [
            LedgerAccount(
                owner_type=LedgerOwnerType.PLATFORM,
                owner_id=None,
                purpose=LedgerAccountPurpose.REVENUE,
                currency="KES",
            ),
            LedgerAccount(
                owner_type=LedgerOwnerType.PLATFORM,
                owner_id=None,
                purpose=LedgerAccountPurpose.REVENUE,
                currency="KES",
            ),
        ]
    )
    with pytest.raises(IntegrityError):
        await session.commit()
