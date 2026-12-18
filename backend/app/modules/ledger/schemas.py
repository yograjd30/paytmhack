"""Pydantic schemas and value objects for the double-entry ledger."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.core.money import Paise


class AccountKind(StrEnum):
    """Allowed ledger account kinds."""

    MERCHANT = "merchant"
    LENDER = "lender"
    FEE = "fee"
    SUSPENSE = "suspense"


class EntryDirection(StrEnum):
    """Double-entry posting direction."""

    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class PostingLine(BaseModel):
    """Single debit or credit line within a balanced ledger transaction."""

    model_config = ConfigDict(extra="forbid")

    account_id: str
    direction: EntryDirection
    amount_paise: Paise = Field(gt=0)


class LedgerEntryOut(BaseModel):
    """Serialized immutable ledger entry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    txn_id: str
    idempotency_key: str
    account_id: str
    direction: str
    amount_paise: int
    event_type: str
    reference_id: str
    reversal_of_txn_id: str | None
    created_at: datetime


class LedgerTransactionOut(BaseModel):
    """Result of posting or replaying a ledger transaction."""

    txn_id: str
    idempotency_key: str
    entries: list[LedgerEntryOut]
    idempotent_replay: bool = False


class ReconciliationReport(BaseModel):
    """Comparison of ledger totals against mock external settlement/disbursal records."""

    matched: bool
    ledger_disbursed_paise: int
    expected_disbursed_paise: int
    ledger_repaid_paise: int
    expected_repaid_paise: int
    disbursal_diff_paise: int
    repayment_diff_paise: int
