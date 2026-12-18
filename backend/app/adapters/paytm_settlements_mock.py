"""Mock Paytm settlements adapter.

All data returned by this adapter is synthetic and labelled `synthetic_paytm_mock`.
"""

import hashlib
import hmac
import time
from datetime import date, timedelta

from app.core.config import get_settings
from app.core.errors import AppError
from ml.simulate.settlements import (
    MerchantArchetype,
    SyntheticSettlement,
    generate_settlement_series,
)


def sign_mock_webhook(payload: str, timestamp: int | None = None) -> tuple[str, int]:
    """Sign a mock adapter payload with HMAC-SHA256 and timestamp."""
    ts = timestamp if timestamp is not None else int(time.time())
    secret = get_settings().internal_adapter_hmac_secret or "mock-adapter-dev-secret"
    msg = f"{ts}.{payload}".encode()
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return sig, ts


def verify_mock_webhook(
    payload: str,
    *,
    signature: str,
    timestamp: int,
    max_skew_seconds: int = 300,
) -> None:
    """Verify HMAC signature and timestamp window to prevent replay attacks."""
    now = int(time.time())
    if abs(now - timestamp) > max_skew_seconds:
        raise AppError(
            code="REPLAY_DETECTED",
            message="Adapter payload timestamp is outside the allowed window.",
            status_code=401,
        )
    expected_sig, _ = sign_mock_webhook(payload, timestamp=timestamp)
    if not hmac.compare_digest(signature, expected_sig):
        raise AppError(
            code="INVALID_SIGNATURE",
            message="Adapter payload signature is invalid.",
            status_code=401,
        )


def fetch_mock_settlements(
    *,
    merchant_id: str,
    archetype: MerchantArchetype,
    days: int = 90,
    end_date: date | None = None,
    seed: int = 42,
) -> list[SyntheticSettlement]:
    """Fetch synthetic daily settlements from the mock Paytm adapter."""
    end = end_date or date.today()
    start = end - timedelta(days=days - 1)
    return generate_settlement_series(
        merchant_id=merchant_id,
        archetype=archetype,
        start_date=start,
        days=days,
        seed=seed,
    )
