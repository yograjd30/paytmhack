"""FastAPI application factory, request ID middleware, and health endpoint."""

from collections.abc import Awaitable, Callable
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.errors import register_exception_handlers, request_id_ctx
from app.core.logging import configure_logging, get_logger
from app.modules.audit.router import router as audit_router
from app.modules.collections.router import router as collections_router
from app.modules.consent.router import router as consent_router
from app.modules.demo.router import router as demo_router
from app.modules.explainer.router import router as explainer_router
from app.modules.identity.router import router as identity_router
from app.modules.loans.router import router as loans_router
from app.modules.merchants.router import router as merchants_router
from app.modules.offers.router import router as offers_router
from app.modules.ops.router import lender_router
from app.modules.ops.router import router as ops_router
from app.modules.repayment.router import router as repayment_router

logger = get_logger(__name__)


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    service: str
    env: str


def create_app() -> FastAPI:
    """Create and configure the Flex Line FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Flex Line API",
        version="0.1.0",
        docs_url="/api/docs" if settings.app_env != "production" else None,
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        rid = request.headers.get("X-Request-ID") or str(uuid4())
        token = request_id_ctx.set(rid)
        structlog.contextvars.bind_contextvars(request_id=rid)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            structlog.contextvars.clear_contextvars()
            request_id_ctx.reset(token)

    register_exception_handlers(app)

    app.include_router(identity_router)
    app.include_router(merchants_router)
    app.include_router(consent_router)
    app.include_router(offers_router)
    app.include_router(loans_router)
    app.include_router(repayment_router)
    app.include_router(collections_router)
    app.include_router(explainer_router)
    app.include_router(ops_router)
    app.include_router(lender_router)
    app.include_router(demo_router)
    app.include_router(audit_router)

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        """Public liveness/readiness endpoint."""
        return HealthResponse(
            status="ok",
            service=settings.app_name,
            env=settings.app_env,
        )

    return app


app = create_app()
