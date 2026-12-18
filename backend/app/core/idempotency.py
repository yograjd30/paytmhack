"""Idempotency-Key header dependency for write endpoints."""

from fastapi import Header

from app.core.errors import AppError


def require_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str:
    """Require a non-empty Idempotency-Key header on state-changing/money-moving writes."""
    if idempotency_key is None or not idempotency_key.strip():
        raise AppError(
            code="VALIDATION_FAILED",
            message="Idempotency-Key header is required.",
            status_code=422,
        )
    return idempotency_key.strip()
