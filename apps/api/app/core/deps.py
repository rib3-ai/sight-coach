"""Shared FastAPI dependencies: DB session, current user, role guards, ownership checks.

Every endpoint checks role and ownership (guide Section 7): a player can only read their
own bookings, admin routes need the admin role.
"""

import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.users.models import User, UserRole, UserStatus

SessionDep = Annotated[AsyncSession, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    session: SessionDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if creds is None:
        raise AppError(401, "not_authenticated", "Missing bearer token")
    try:
        claims = decode_access_token(creds.credentials)
        user_id = uuid.UUID(str(claims["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AppError(401, "invalid_token", "Invalid or expired token") from exc

    user = await session.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise AppError(401, "invalid_token", "Invalid or expired token")
    if user.status != UserStatus.ACTIVE:
        raise AppError(403, "account_inactive", "This account is not active")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[[User], Awaitable[User]]:
    async def _guard(user: CurrentUser) -> User:
        if user.role not in roles:
            raise AppError(403, "forbidden_role", "You do not have access to this resource")
        return user

    return _guard


CurrentAdmin = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
CurrentCoach = Annotated[User, Depends(require_roles(UserRole.COACH))]
CurrentPlayer = Annotated[User, Depends(require_roles(UserRole.PLAYER))]


def ensure_owner(owner_user_id: uuid.UUID, user: User) -> None:
    """Raise 403 unless `user` owns the resource. Admins pass (their actions are audited)."""
    if user.role != UserRole.ADMIN and owner_user_id != user.id:
        raise AppError(403, "not_owner", "You do not have access to this resource")


def client_ip(request: Request) -> str:
    """Caller IP. Proxy headers are trusted only when TRUST_PROXY_HEADERS=true (Cloudflare)."""
    if get_settings().trust_proxy_headers:
        forwarded = (
            request.headers.get("cf-connecting-ip")
            or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        )
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"
