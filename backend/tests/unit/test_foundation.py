"""Phase 0 foundation smoke tests."""

from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import AppError
from app.core.logging import pii_scrubber_processor, scrub_text
from app.core.money import Paise, bps_of, format_inr, rupees_to_paise, to_paise
from app.main import create_app


def test_health_endpoint_returns_ok_and_request_id() -> None:
    app = create_app()
    client = TestClient(app)

    res = client.get("/health", headers={"X-Request-ID": "req-smoke-123"})

    assert res.status_code == 200
    assert res.headers["X-Request-ID"] == "req-smoke-123"
    assert res.json() == {"status": "ok", "service": "flex-line", "env": "local"}


def test_app_error_uses_standard_envelope() -> None:
    app: FastAPI = create_app()

    @app.get("/_test/error")
    def raise_test_error() -> None:
        raise AppError(
            code="CONSENT_REQUIRED",
            message="Consent is required to read settlements.",
            status_code=403,
        )

    client = TestClient(app)
    res = client.get("/_test/error", headers={"X-Request-ID": "req-err-1"})

    assert res.status_code == 403
    body = res.json()
    assert body["error"]["code"] == "CONSENT_REQUIRED"
    assert body["error"]["message"] == "Consent is required to read settlements."
    assert body["error"]["request_id"] == "req-err-1"


def test_money_paise_primitives_and_inr_formatting() -> None:
    assert to_paise(150000) == Paise(150000)
    assert rupees_to_paise(1500) == Paise(150000)
    assert rupees_to_paise(Decimal("12.345")) == Paise(1235)
    assert bps_of(Paise(400000), 1000) == Paise(40000)
    assert format_inr(Paise(10000000)) == "₹1,00,000"
    assert format_inr(Paise(-4200)) == "-₹42"

    with pytest.raises(TypeError):
        to_paise(12.5)  # type: ignore[arg-type]


def test_pii_scrubber_redacts_sensitive_fields_and_patterns() -> None:
    raw = "Call 9876543210 or email ramesh@example.com PAN ABCDE1234F"
    scrubbed = scrub_text(raw)
    assert "9876543210" not in scrubbed
    assert "ramesh@example.com" not in scrubbed
    assert "ABCDE1234F" not in scrubbed

    event = pii_scrubber_processor(
        None,
        "info",
        {"event": "login", "password": "secret-value", "nested": {"phone": "9876543210"}},
    )
    assert event["password"] == "[REDACTED]"
    assert event["nested"]["phone"] == "[REDACTED]"
