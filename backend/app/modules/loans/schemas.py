"""Pydantic schemas and state enum for loans."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class LoanState(StrEnum):
    """Loan lifecycle states from architecture.md section 2.3."""

    OFFERED = "OFFERED"
    ACCEPTED = "ACCEPTED"
    COOLING_OFF = "COOLING_OFF"
    DISBURSED = "DISBURSED"
    REPAYING = "REPAYING"
    PAUSED = "PAUSED"
    CLOSED = "CLOSED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    DELINQUENT = "DELINQUENT"
    DEFAULTED = "DEFAULTED"


class LoanOut(BaseModel):
    """Serialized loan record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    offer_id: str
    lender_loan_ref: str
    disbursal_utr: str | None
    disbursal_txn_id: str | None
    principal_paise: int
    outstanding_principal_paise: int
    accrued_interest_paise: int
    apr_bps: int
    state: str
    repay_pct_bps: int
    daily_cap_paise: int
    pause_threshold_paise: int
    base_tenor_days: int
    max_tenor_days: int
    extension_days_used: int
    callback_required: bool
    cooling_off_ends_at: datetime
    created_at: datetime
