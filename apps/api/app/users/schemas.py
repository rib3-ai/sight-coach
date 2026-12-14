"""Auth and identity schemas (owner: Hope)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.core.phone import PhoneE164
from app.core.schemas import APIModel
from app.users.models import UserRole, UserStatus


class OTPRequest(BaseModel):
    phone: PhoneE164


class OTPRequested(BaseModel):
    expires_in_s: int
    resend_after_s: int


class OTPVerify(BaseModel):
    phone: PhoneE164
    code: str = Field(pattern=r"^\d{4,8}$")
    # Needed only on first sign-up. Admins are never self-registered.
    role: Literal["player", "coach"] | None = None


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in_s: int
    is_new_user: bool = False


class RefreshRequest(BaseModel):
    refresh_token: str


class MeOut(APIModel):
    id: uuid.UUID
    phone: str
    email: EmailStr | None
    role: UserRole
    status: UserStatus
    locale: str
    created_at: datetime
