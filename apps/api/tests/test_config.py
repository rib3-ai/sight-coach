import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_local_allows_dev_secret() -> None:
    assert Settings(environment="local").environment == "local"


@pytest.mark.parametrize("secret", ["local-dev-only-jwt-secret-not-for-real-use", "too-short"])
def test_staging_rejects_weak_jwt_secret(secret: str) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(environment="staging", jwt_secret=secret)


def test_staging_accepts_strong_secret() -> None:
    assert Settings(environment="production", jwt_secret="x" * 48).environment == "production"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0712345678", "+254712345678"),
        ("+254 712 345 678", "+254712345678"),
        ("254712345678", "+254712345678"),
    ],
)
def test_kenyan_phone_formats_normalise_to_e164(raw: str, expected: str) -> None:
    from app.core.phone import normalize_phone

    assert normalize_phone(raw) == expected
