from httpx import AsyncClient


async def test_health_returns_envelope(client: AsyncClient) -> None:
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"data": {"status": "ok"}, "error": None, "meta": {}}


async def test_unknown_route_uses_error_envelope(client: AsyncClient) -> None:
    res = await client.get("/api/v1/does-not-exist")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "http_404"


async def test_validator_error_returns_422_envelope(client: AsyncClient) -> None:
    """Custom validators raise ValueError; the details must still serialise (was a 500)."""
    res = await client.post("/api/v1/auth/otp/request", json={"phone": "12"})
    assert res.status_code == 422
    body = res.json()
    assert body["error"]["code"] == "validation_error"
    assert "invalid phone number" in str(body["error"]["details"])
