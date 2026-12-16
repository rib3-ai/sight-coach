"""Auth and identity routes (owner: Hope). Guide Section 7."""

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser
from app.core.errors import Envelope, ok
from app.core.ratelimit import rate_limit
from app.core.stubs import not_implemented
from app.users.schemas import MeOut, OTPRequest, OTPRequested, OTPVerify, RefreshRequest, TokenPair

router = APIRouter(tags=["auth"])


@router.post(
    "/auth/otp/request",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("otp_request_ip", limit=20, window_s=3600))],
)
async def request_otp(body: OTPRequest) -> Envelope[OTPRequested]:
    """Send a one-time code by SMS. Also throttled per phone number."""
    not_implemented()


@router.post(
    "/auth/otp/verify",
    dependencies=[Depends(rate_limit("otp_verify_ip", limit=30, window_s=3600))],
)
async def verify_otp(body: OTPVerify) -> Envelope[TokenPair]:
    """Exchange a valid code for tokens. Creates the user on first sign-up."""
    not_implemented()


@router.post(
    "/auth/refresh", dependencies=[Depends(rate_limit("refresh_ip", limit=60, window_s=3600))]
)
async def refresh(body: RefreshRequest) -> Envelope[TokenPair]:
    """Rotate the refresh token and issue a new access token."""
    not_implemented()


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(body: RefreshRequest, user: CurrentUser) -> None:
    """Revoke the refresh token family."""
    not_implemented()


@router.get("/me")
async def me(user: CurrentUser) -> Envelope[MeOut]:
    """The logged-in user's account."""
    return ok(MeOut.model_validate(user))
