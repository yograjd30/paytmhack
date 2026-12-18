"""Forecast repository (DB access only)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.forecasting.models import Forecast


class ForecastRepository:
    """Data-access layer for forecasts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, forecast: Forecast) -> Forecast:
        """Persist a forecast record."""
        self.db.add(forecast)
        self.db.flush()
        return forecast

    def get_latest_for_merchant(self, merchant_id: str) -> Forecast | None:
        """Fetch most recent forecast for a merchant."""
        stmt = (
            select(Forecast)
            .where(Forecast.merchant_id == merchant_id)
            .order_by(Forecast.generated_at.desc())
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none()
