"""Dev-only login (owner: Hope). LOCAL DEVELOPMENT ONLY.

Issues an access token for a phone number without OTP, so the frontend can be built and
tested before real auth lands (decision 0001). It is:
- mounted only when ENVIRONMENT=local (see app.main.create_app),
- re-checked on every request, so a mounting mistake still returns 404,
- left out of the exported openapi.json, so generated clients never include it.
Remove it once real auth ships.
"""

import logging
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.deps import SessionDep
from app.core.errors import AppError, Envelope, ok
from app.core.phone import PhoneE164
from app.core.security import create_access_token
from app.users.models import User, UserRole
from app.users.schemas import MeOut

log = logging.getLogger(__name__)


def _local_only() -> None:
    if get_settings().environment != "local":
        raise AppError(404, "http_404", "Not Found")


router = APIRouter(prefix="/dev", tags=["dev (local only)"], dependencies=[Depends(_local_only)])


class DevLoginIn(BaseModel):
    phone: PhoneE164
    # Used only when the phone is new. Admin is allowed here so admin screens can be tested.
    role: Literal["player", "coach", "admin"] = "player"


class DevLoginOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in_s: int
    is_new_user: bool
    user: MeOut


@router.post("/login")
async def dev_login(body: DevLoginIn, session: SessionDep) -> Envelope[DevLoginOut]:
    """Log in as any phone number, creating the user if needed. No OTP. Local only."""
    user = await session.scalar(select(User).where(User.phone == body.phone))
    is_new = user is None
    if user is None:
        user = User(phone=body.phone, role=UserRole(body.role))
        session.add(user)
        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise AppError(409, "dev_login_conflict", "User created concurrently, retry") from exc
    elif user.role.value != body.role:
        raise AppError(
            409,
            "dev_role_mismatch",
            f"This phone already belongs to a {user.role.value}. Use another phone number.",
        )

    log.warning("DEV LOGIN used for user %s (%s)", user.id, user.role.value)
    settings = get_settings()
    return ok(
        DevLoginOut(
            access_token=create_access_token(user.id, body.role),
            expires_in_s=settings.access_token_minutes * 60,
            is_new_user=is_new,
            user=MeOut.model_validate(user),
        )
    )
