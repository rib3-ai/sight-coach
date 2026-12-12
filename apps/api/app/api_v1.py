"""Mounts every module's router under /api/v1."""

from fastapi import APIRouter

from app.admin.router import router as admin_router
from app.bookings.router import router as bookings_router
from app.coaches.router import router as coaches_router
from app.core.errors import Envelope, ok
from app.disputes.router import router as disputes_router
from app.ledger.router import router as ledger_router
from app.notifications.router import router as notifications_router
from app.players.router import router as players_router
from app.reviews.router import router as reviews_router
from app.sessions.router import router as sessions_router
from app.users.router import router as users_router

api_router = APIRouter(prefix="/api/v1")


@api_router.get("/health", tags=["health"])
async def health() -> Envelope[dict[str, str]]:
    return ok({"status": "ok"})


for r in (
    users_router,
    coaches_router,
    players_router,
    bookings_router,
    sessions_router,
    reviews_router,
    disputes_router,
    admin_router,
    notifications_router,
    ledger_router,
):
    api_router.include_router(r)
