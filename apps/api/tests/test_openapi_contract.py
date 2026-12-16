"""The v1 contract (guide Section 7) is fully declared, and stubs answer with the envelope.

Payment routes (/payments/*, /webhooks/*) are Brian's and are mounted when his module lands.
"""

import uuid

import pytest
from httpx import AsyncClient

from app.main import app

EXPECTED = {
    # auth
    ("post", "/api/v1/auth/otp/request"),
    ("post", "/api/v1/auth/otp/verify"),
    ("post", "/api/v1/auth/refresh"),
    ("post", "/api/v1/auth/logout"),
    ("get", "/api/v1/me"),
    # players
    ("get", "/api/v1/players/me"),
    ("patch", "/api/v1/players/me"),
    ("post", "/api/v1/players/me/games"),
    ("post", "/api/v1/players/me/passport-entries"),
    ("post", "/api/v1/players/me/coachability"),
    ("get", "/api/v1/players/{player_id}"),
    # coaches + search
    ("get", "/api/v1/coaches/me"),
    ("patch", "/api/v1/coaches/me"),
    ("post", "/api/v1/coaches/me/services"),
    ("post", "/api/v1/coaches/me/credentials"),
    ("post", "/api/v1/coaches/me/availability"),
    ("get", "/api/v1/coaches"),
    ("get", "/api/v1/coaches/{coach_id}"),
    # bookings
    ("post", "/api/v1/bookings"),
    ("get", "/api/v1/bookings"),
    ("get", "/api/v1/bookings/{booking_id}"),
    ("post", "/api/v1/bookings/{booking_id}/cancel"),
    ("post", "/api/v1/bookings/{booking_id}/reschedule"),
    ("post", "/api/v1/bookings/{booking_id}/evidence"),
    # sessions
    ("post", "/api/v1/sessions/{booking_id}/start"),
    ("post", "/api/v1/sessions/{booking_id}/complete"),
    ("post", "/api/v1/sessions/{booking_id}/confirm"),
    ("post", "/api/v1/sessions/{booking_id}/feedback"),
    # payouts
    ("get", "/api/v1/coaches/me/earnings"),
    ("post", "/api/v1/coaches/me/payout-method"),
    ("get", "/api/v1/payouts"),
    # reviews
    ("post", "/api/v1/bookings/{booking_id}/review"),
    ("get", "/api/v1/coaches/{coach_id}/reviews"),
    # disputes
    ("post", "/api/v1/bookings/{booking_id}/dispute"),
    ("post", "/api/v1/disputes/{dispute_id}/evidence"),
    ("get", "/api/v1/disputes/{dispute_id}"),
    # admin
    ("get", "/api/v1/admin/verification-queue"),
    ("post", "/api/v1/admin/coaches/{coach_id}/verify"),
    ("get", "/api/v1/admin/disputes"),
    ("post", "/api/v1/admin/disputes/{dispute_id}/resolve"),
    ("get", "/api/v1/admin/payments"),
    ("post", "/api/v1/admin/refunds/{refund_id}/approve"),
    ("get", "/api/v1/admin/audit"),
    # ai
    ("post", "/api/v1/ai/coach-recommendations"),
    ("post", "/api/v1/ai/review-draft"),
    ("post", "/api/v1/ai/evidence-summary"),
}


def _operations() -> set[tuple[str, str]]:
    spec = app.openapi()
    return {(m, p) for p, ops in spec["paths"].items() for m in ops}


def test_every_section7_route_is_declared() -> None:
    missing = EXPECTED - _operations()
    assert not missing, f"missing from OpenAPI: {sorted(missing)}"


def test_openapi_version_and_envelope() -> None:
    spec = app.openapi()
    assert spec["openapi"].startswith("3.1")
    me = spec["paths"]["/api/v1/me"]["get"]["responses"]["200"]["content"]["application/json"]
    schema_ref = me["schema"]["$ref"].split("/")[-1]
    props = spec["components"]["schemas"][schema_ref]["properties"]
    assert set(props) == {"data", "error", "meta"}


def test_money_creating_admin_routes_require_idempotency_key() -> None:
    spec = app.openapi()
    for path in (
        "/api/v1/admin/refunds/{refund_id}/approve",
        "/api/v1/admin/disputes/{dispute_id}/resolve",
        "/api/v1/bookings",
    ):
        params = spec["paths"][path]["post"].get("parameters", [])
        assert any(p["name"] == "Idempotency-Key" and p["required"] for p in params), path


async def test_public_stub_returns_501_envelope(client: AsyncClient) -> None:
    res = await client.get(f"/api/v1/coaches/{uuid.uuid4()}/reviews")
    assert res.status_code == 501
    assert res.json()["data"] is None
    assert res.json()["error"]["code"] == "not_implemented"


@pytest.mark.parametrize("path", ["/api/v1/me", "/api/v1/players/me", "/api/v1/admin/audit"])
async def test_guarded_stubs_require_auth(client: AsyncClient, path: str) -> None:
    res = await client.get(path)
    assert res.status_code == 401
