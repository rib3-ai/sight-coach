"""FastAPI entrypoint: `uvicorn app.main:app --reload`."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api_v1 import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers


def create_app(*, dev_routes: bool | None = None) -> FastAPI:
    """dev_routes defaults to ENVIRONMENT=local. The OpenAPI export passes False."""
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", debug=settings.debug)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router)
    if dev_routes is None:
        dev_routes = settings.environment == "local"
    if dev_routes and settings.environment == "local":
        from app.users.dev_router import router as dev_router

        app.include_router(dev_router, prefix="/api/v1")
    return app


app = create_app()
