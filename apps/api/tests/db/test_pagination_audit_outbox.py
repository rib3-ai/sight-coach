"""Pagination, audit log helper and the domain-event outbox."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.models import AuditLog
from app.core.audit import record_audit
from app.core.events import DomainEvent, OutboxPublisher
from app.core.models import DomainEventRecord
from app.core.pagination import PageParams, paginate
from app.users.models import User, UserRole


async def test_paginate_returns_page_and_total(session: AsyncSession) -> None:
    prefix = f"+25479{uuid.uuid4().int % 10**3:03d}"
    session.add_all([User(phone=f"{prefix}{i:04d}", role=UserRole.PLAYER) for i in range(5)])
    await session.commit()

    stmt = select(User).where(User.phone.startswith(prefix)).order_by(User.phone)
    items, meta = await paginate(session, stmt, PageParams(limit=2, offset=2))

    assert [u.phone for u in items] == [f"{prefix}0002", f"{prefix}0003"]
    assert meta == {"limit": 2, "offset": 2, "total": 5}


async def test_record_audit_writes_in_callers_transaction(session: AsyncSession) -> None:
    entity_id = uuid.uuid4()
    await record_audit(
        session,
        actor_id=None,
        action="refund.approve",
        entity="refund",
        entity_id=entity_id,
        after={"reason": "coach no-show"},
        ip="203.0.113.7",
    )
    await session.rollback()  # rolled back with the change: nothing persisted
    assert (
        await session.scalar(select(AuditLog).where(AuditLog.entity_id == str(entity_id)))
    ) is None

    await record_audit(
        session,
        actor_id=None,
        action="refund.approve",
        entity="refund",
        entity_id=entity_id,
        after={"reason": "coach no-show"},
        ip="203.0.113.7",
    )
    await session.commit()
    log = await session.scalar(select(AuditLog).where(AuditLog.entity_id == str(entity_id)))
    assert log is not None
    assert log.after == {"reason": "coach no-show"}
    assert str(log.ip) == "203.0.113.7"


async def test_outbox_publisher_stores_unpublished_event(session: AsyncSession) -> None:
    booking_id = str(uuid.uuid4())
    event = DomainEvent(name="booking.created", payload={"booking_id": booking_id})
    await OutboxPublisher(session).publish(event)
    await session.commit()

    row = await session.get(DomainEventRecord, event.id)
    assert row is not None
    assert row.name == "booking.created"
    assert row.payload == {"booking_id": booking_id}
    assert row.published_at is None
