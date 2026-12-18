"""Pydantic schemas for settlement forecasting."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class ForecastDayPoint(BaseModel):
    """Single day's quantile forecast in integer paise."""

    forecast_date: date
    p10_paise: int
    p50_paise: int
    p90_paise: int


class ForecastOut(BaseModel):
    """14-day settlement forecast response."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    generated_at: datetime
    horizon_days: int
    model_version: str
    points: list[ForecastDayPoint]
