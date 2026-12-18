"""Mock UPI disbursal adapter (no real money movement)."""

from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True, slots=True)
class MockDisbursalReceipt:
    """Mock UPI payout receipt."""

    utr: str
    amount_paise: int
    status: str
    is_mock: bool = True


def disburse_via_mock_upi(*, merchant_id: str, amount_paise: int) -> MockDisbursalReceipt:
    """Simulate a UPI disbursal to the merchant's settlement account."""
    _ = merchant_id
    return MockDisbursalReceipt(
        utr=f"MOCKUTR{uuid4().hex[:12].upper()}",
        amount_paise=amount_paise,
        status="SUCCESS",
        is_mock=True,
    )
