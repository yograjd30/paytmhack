"""Structured JSON logging with mandatory PII scrubbing processor."""

import logging
import re
from collections.abc import MutableMapping
from typing import Any

import structlog

_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[-\s]?)?[6-9]\d{9}(?!\d)")
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "authorization",
        "cookie",
        "phone",
        "mobile",
        "email",
        "pan",
        "aadhaar",
        "account_number",
        "upi_id",
        "name",
        "address",
    }
)


def scrub_text(value: str) -> str:
    """Redact common Indian PII patterns (email, phone, PAN, Aadhaar) from strings."""
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
    text = _PHONE_RE.sub("[REDACTED_PHONE]", text)
    text = _PAN_RE.sub("[REDACTED_PAN]", text)
    text = _AADHAAR_RE.sub("[REDACTED_AADHAAR]", text)
    return text


def _scrub_value(key: str, val: Any) -> Any:
    if key.lower() in _SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(val, str):
        return scrub_text(val)
    if isinstance(val, dict):
        return {str(k): _scrub_value(str(k), v) for k, v in val.items()}
    if isinstance(val, list):
        return [_scrub_value(key, item) for item in val]
    return val


def pii_scrubber_processor(
    _logger: Any, _method_name: str, event_dict: MutableMapping[str, Any]
) -> dict[str, Any]:
    """Structlog processor that redacts sensitive keys and PII patterns on every log line."""
    return {k: _scrub_value(k, v) for k, v in event_dict.items()}


def configure_logging(log_level: str = "INFO") -> None:
    """Configure structlog for JSON output with PII scrubbing."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(level=level, format="%(message)s")

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            pii_scrubber_processor,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger."""
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(name)
    return logger
