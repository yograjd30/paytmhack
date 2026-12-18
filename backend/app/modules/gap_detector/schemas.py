"""Pydantic schemas for gap detection."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class SupplierObligation(BaseModel):
    """Known upcoming supplier or distributor payment."""

    due_date: date
    amount_paise: int
    label: str = "Supplier payment"


class GapEventOut(BaseModel):
    """Detected shortfall event."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    forecast_id: str
    shortfall_paise: int
    window_start: date
    window_end: date
    gap_detected: bool
    created_at: datetime
