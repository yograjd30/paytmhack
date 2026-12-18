"""Pydantic schemas for decisioning and model inventory."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class DecisionOut(BaseModel):
    """Serialized credit decision with reason codes."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    gap_event_id: str | None
    outcome: str
    amount_paise: int
    reason_codes: list[str]
    model_version: str
    inputs_hash: str
    ai_mode: str
    risk_score_bps: int
    created_at: datetime


class ModelInventoryOut(BaseModel):
    """Serialized model inventory entry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    version: str
    tier: str
    metrics: dict[str, Any]
    approved_by: str
    created_at: datetime
