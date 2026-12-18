"""Pydantic schemas for ops console and lender read-only endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class KillSwitchRequestIn(BaseModel):
    """Request to enable or disable AI decisioning (requires second approver)."""

    model_config = ConfigDict(extra="forbid")

    scope: str = Field(default="global", min_length=2, max_length=64)
    enabled: bool


class KillSwitchOut(BaseModel):
    """Serialized kill-switch state or pending request."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    scope: str
    enabled: bool
    requested_by: str
    approved_by: str | None
    updated_at: datetime


class PortfolioMetricsOut(BaseModel):
    """Ops portfolio and pilot kill-metric summary."""

    total_merchants: int
    total_loans: int
    active_loans: int
    paused_loans: int
    delinquent_loans: int
    total_disbursed_paise: int
    total_outstanding_paise: int
    ai_kill_switch_active: bool
    pilot_kill_metric_status: str
    delinquency_rate_bps: int


class LenderLoanSummary(BaseModel):
    """Read-only loan summary for the regulated lender partner."""

    loan_id: str
    lender_loan_ref: str
    principal_paise: int
    outstanding_principal_paise: int
    state: str
    apr_bps: int
    extension_days_used: int
    created_at: datetime


class LenderPortfolioOut(BaseModel):
    """Read-only lender portfolio view (no merchant PII)."""

    lender_id: str
    total_loans: int
    total_principal_paise: int
    total_outstanding_paise: int
    loans: list[LenderLoanSummary]
