"""Response envelope `{ data, error, meta }` with machine-readable error codes (guide Section 7)."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException  # base class: also catches routing 404/405


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any | None = None


class Envelope[T](BaseModel):
    data: T | None = None
    error: ErrorBody | None = None
    meta: dict[str, Any] = {}


def ok[T](data: T, **meta: Any) -> Envelope[T]:
    return Envelope[T](data=data, meta=meta)


class AppError(Exception):
    """Raise for expected business errors, e.g. AppError(409, "booking_slot_taken", "...")."""

    def __init__(self, status_code: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def _error_response(status_code: int, code: str, message: str, details: Any = None) -> JSONResponse:
    body = Envelope[None](error=ErrorBody(code=code, message=message, details=details))
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(HTTPException)
    async def _http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return _error_response(exc.status_code, f"http_{exc.status_code}", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # jsonable_encoder: errors() can hold raw exceptions (e.g. ValueError in ctx).
        details = jsonable_encoder(exc.errors(), custom_encoder={Exception: str})
        return _error_response(422, "validation_error", "Invalid request", details)
