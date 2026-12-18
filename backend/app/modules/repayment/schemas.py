"""Pydantic schemas for repayments."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class RepaymentOut(BaseModel):
    """Serialized daily repayment entry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    loan_id: str
    repayment_date: date
    settlement_paise: int
    due_paise: int
    collected_paise: int
    interest_accrued_paise: int
    status: str
    ledger_txn_id: str | None
    created_at: datetime
