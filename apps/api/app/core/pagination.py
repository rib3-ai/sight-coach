"""Pagination for every list endpoint (guide Section 7). Offset-based, max 100 per page."""

from typing import Annotated, Any

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

MAX_LIMIT = 100


class PageParams(BaseModel):
    limit: int = 20
    offset: int = 0


def page_params(
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PageParams:
    return PageParams(limit=limit, offset=offset)


Pagination = Annotated[PageParams, Depends(page_params)]


async def paginate[T](
    session: AsyncSession, stmt: Select[T], params: PageParams
) -> tuple[list[T], dict[str, Any]]:
    """Run `stmt` for one page. Returns (items, meta) where meta goes in the envelope."""
    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    items = list((await session.scalars(stmt.limit(params.limit).offset(params.offset))).all())
    return items, {"limit": params.limit, "offset": params.offset, "total": total or 0}
