"""Mock regulated lender adapter (all responses synthetic/mocked)."""

from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True, slots=True)
class MockLenderApproval:
    """Mock lender booking confirmation."""

    lender_id: str
    lender_loan_ref: str
    approved: bool
    is_mock: bool = True


def book_loan_with_mock_lender(*, merchant_id: str, principal_paise: int) -> MockLenderApproval:
    """Book a discrete micro-draw with the mock regulated lender."""
    _ = (merchant_id, principal_paise)
    return MockLenderApproval(
        lender_id="lender-mock-nbfc-01",
        lender_loan_ref=f"MOCK-LN-{uuid4().hex[:10].upper()}",
        approved=True,
        is_mock=True,
    )
