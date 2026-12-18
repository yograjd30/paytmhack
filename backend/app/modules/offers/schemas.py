"""Pydantic schemas for offers and Key Fact Statement (KFS)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class KeyFactStatement(BaseModel):
    """Plain-language Key Fact Statement (RBI Digital Lending Directions 2025)."""

    principal_paise: int
    total_repayable_paise: int
    total_interest_paise: int
    cost_per_day_paise: int
    apr_bps: int
    processing_fee_paise: int
    base_tenor_days: int
    max_tenor_days: int
    repay_pct_bps: int
    daily_cap_paise: int
    pause_threshold_paise: int
    cooling_off_hours: int
    grievance_contact: str
    schedule_rule_summary: str


class OfferOut(BaseModel):
    """Serialized credit offer."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    decision_id: str
    principal_paise: int
    apr_bps: int
    total_cost_paise: int
    cost_per_day_paise: int
    base_tenor_days: int
    max_tenor_days: int
    repay_pct_bps: int
    daily_cap_paise: int
    pause_threshold_paise: int
    kfs_json: dict[str, Any]
    status: str
    expires_at: datetime
    created_at: datetime
