"""Deterministic gap detector service."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.modules.forecasting.schemas import ForecastOut
from app.modules.gap_detector.models import GapEvent
from app.modules.gap_detector.repository import GapEventRepository
from app.modules.gap_detector.schemas import GapEventOut, SupplierObligation


def detect_cash_gap(
    db: Session,
    *,
    forecast: ForecastOut,
    opening_cash_paise: int,
    obligations: list[SupplierObligation],
) -> GapEventOut:
    """Detect a probable cash shortfall using forecast p10 and known obligations."""
    by_date: dict[object, int] = {}
    for ob in obligations:
        by_date[ob.due_date] = by_date.get(ob.due_date, 0) + ob.amount_paise

    cash = opening_cash_paise
    min_cash = opening_cash_paise
    first_shortfall_date = forecast.points[0].forecast_date
    min_cash_date = forecast.points[0].forecast_date
    found_shortfall = False

    for pt in forecast.points:
        cash += pt.p10_paise
        cash -= by_date.get(pt.forecast_date, 0)
        if cash < 0 and not found_shortfall:
            first_shortfall_date = pt.forecast_date
            found_shortfall = True
        if cash < min_cash:
            min_cash = cash
            min_cash_date = pt.forecast_date

    shortfall_paise = abs(min_cash) if min_cash < 0 else 0
    window_start = first_shortfall_date if shortfall_paise > 0 else forecast.points[0].forecast_date
    window_end = min_cash_date if shortfall_paise > 0 else forecast.points[-1].forecast_date

    event = GapEvent(
        id=str(uuid4()),
        merchant_id=forecast.merchant_id,
        forecast_id=forecast.id,
        shortfall_paise=shortfall_paise,
        window_start=window_start,
        window_end=window_end,
    )
    if shortfall_paise > 0:
        repo = GapEventRepository(db)
        repo.create(event)
        db.commit()

    return GapEventOut(
        id=event.id,
        merchant_id=event.merchant_id,
        forecast_id=event.forecast_id,
        shortfall_paise=shortfall_paise,
        window_start=window_start,
        window_end=window_end,
        gap_detected=shortfall_paise > 0,
        created_at=event.created_at or datetime.now(UTC),
    )
