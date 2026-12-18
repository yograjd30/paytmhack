"""Pydantic schemas for settlement ingestion."""

from datetime import date

from pydantic import BaseModel, ConfigDict


class SettlementOut(BaseModel):
    """Serialized daily settlement."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    settlement_date: date
    amount_paise: int
    source: str
    is_synthetic: bool


class IngestResultOut(BaseModel):
    """Summary of a settlement ingestion run."""

    merchant_id: str
    inserted_count: int
    source: str
