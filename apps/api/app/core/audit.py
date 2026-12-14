"""Audit log helper. Every admin action writes one (guide Sections 7 and 8.7); admin money
decisions also need a written reason, which goes in `after["reason"]`."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.models import AuditLog


async def record_audit(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    action: str,
    entity: str,
    entity_id: str | uuid.UUID | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    ip: str | None = None,
) -> AuditLog:
    """Add an audit row in the caller's transaction (it commits or rolls back with the change)."""
    log = AuditLog(
        actor_id=actor_id,
        action=action,
        entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None,
        before=before,
        after=after,
        ip=ip if ip and ip != "unknown" else None,
    )
    session.add(log)
    await session.flush()
    return log
