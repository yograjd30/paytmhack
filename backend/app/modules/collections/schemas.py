"""Pydantic schemas for collections early warning and repayment holidays."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class EarlyWarningResult(BaseModel):
    """Result of evaluating actual vs forecast sales for early-warning stress."""

    loan_id: str
    triggered: bool
    ratio_pct: int
    holiday_id: str | None = None
    callback_escalated: bool = False
    reason: str


class RepaymentHolidayOut(BaseModel):
    """Serialized repayment holiday."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    loan_id: str
    merchant_id: str
    start_date: date
    end_date: date
    reason: str
    status: str
    created_at: datetime
