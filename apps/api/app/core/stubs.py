"""Placeholder for contract-first endpoints that are declared but not built yet."""

from typing import NoReturn

from app.core.errors import AppError


def not_implemented() -> NoReturn:
    raise AppError(
        501, "not_implemented", "This endpoint is part of the v1 contract but not built yet"
    )
