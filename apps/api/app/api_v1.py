"""Mounts every module's router under /api/v1."""

import importlib
import importlib.util

from fastapi import APIRouter

from app.admin.router import router as admin_router
from app.assist.router import router as assist_router
from app.bookings.router import router as bookings_router
from app.coaches.router import router as coaches_router
from app.core.errors import Envelope, ok
from app.disputes.router import router as disputes_router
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
    players_router,
    coaches_router,
    bookings_router,
    sessions_router,
    reviews_router,
    disputes_router,
    admin_router,
    assist_router,
):
    api_router.include_router(r)


# Brian's payment routes (/payments/*, /webhooks/*) live in payments/collections and are
# mounted here once that module exposes `router` (guide Section 7: "mounted by Hope's router").
# Same for Benjamin's payouts module if it ever exposes routes.
for _module in ("app.payments.collections.router", "app.payments.payouts.router"):
    if importlib.util.find_spec(_module.rsplit(".", 1)[0]) and importlib.util.find_spec(_module):
        api_router.include_router(importlib.import_module(_module).router)
