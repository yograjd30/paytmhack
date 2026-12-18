"""Seasonal quantile forecasting service."""

import math
from datetime import date, timedelta
from statistics import median
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.audit.service import record_audit_event
from app.modules.forecasting.models import Forecast
from app.modules.forecasting.repository import ForecastRepository
from app.modules.forecasting.schemas import ForecastDayPoint, ForecastOut
from app.modules.ingestion.service import list_merchant_settlements

MODEL_VERSION = "seasonal-quantile-v1"


def _quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def compute_seasonal_quantile_forecast(
    history: list[tuple[date, int]],
    *,
    horizon_days: int = 14,
) -> list[ForecastDayPoint]:
    """Compute a deterministic 14-day (p10, p50, p90) forecast in integer paise."""
    if len(history) < 14:
        raise AppError(
            code="INSUFFICIENT_HISTORY",
            message="At least 14 days of settlement history are required for forecasting.",
            status_code=422,
        )

    ordered = sorted(history, key=lambda x: x[0])
    amounts = [float(a) for _, a in ordered]

    # Exponentially weighted baseline level (alpha=0.12 over trailing window)
    alpha = 0.12
    level = float(median(amounts[:7]))
    for val in amounts:
        level = alpha * val + (1.0 - alpha) * level

    # Day-of-week seasonal multipliers using median ratio to overall median
    overall_med = max(1.0, float(median(amounts[-56:])))
    by_dow: dict[int, list[float]] = {i: [] for i in range(7)}
    for d, amt in ordered[-56:]:
        by_dow[d.weekday()].append(amt / overall_med)

    dow_mult: dict[int, float] = {}
    for dow, ratios in by_dow.items():
        if ratios:
            dow_mult[dow] = max(0.45, min(1.75, float(median(ratios))))
        else:
            dow_mult[dow] = 1.0

    # Empirical multiplicative residuals on trailing window
    residuals: list[float] = []
    for d, amt in ordered[-56:]:
        pred = max(1.0, level * dow_mult[d.weekday()])
        residuals.append(amt / pred)
    residuals.sort()

    q10_mult = max(0.35, min(0.95, _quantile(residuals, 0.10)))
    q50_mult = max(0.75, min(1.25, _quantile(residuals, 0.50)))
    q90_mult = max(1.05, min(1.85, _quantile(residuals, 0.90)))

    last_date = ordered[-1][0]
    points: list[ForecastDayPoint] = []
    for step in range(1, horizon_days + 1):
        target_date = last_date + timedelta(days=step)
        base_pred = level * dow_mult[target_date.weekday()]
        # Widen uncertainty slightly with horizon
        spread_scale = math.sqrt(1.0 + (step - 1) / float(horizon_days))
        p50 = max(10_000, round(base_pred * q50_mult))
        low_gap = max(1_000, round(base_pred * max(0.05, q50_mult - q10_mult) * spread_scale))
        high_gap = max(1_000, round(base_pred * max(0.05, q90_mult - q50_mult) * spread_scale))
        p10 = max(5_000, p50 - low_gap)
        p90 = p50 + high_gap
        points.append(
            ForecastDayPoint(
                forecast_date=target_date,
                p10_paise=p10,
                p50_paise=p50,
                p90_paise=p90,
            )
        )
    return points


def generate_and_store_forecast(
    db: Session,
    *,
    merchant_id: str,
    actor_id: str,
    actor_role: str,
    horizon_days: int = 14,
) -> ForecastOut:
    """Generate a consent-gated 14-day forecast and persist it."""
    settlements = list_merchant_settlements(db, merchant_id=merchant_id, limit=365)
    history = [(s.settlement_date, s.amount_paise) for s in settlements]
    points = compute_seasonal_quantile_forecast(history, horizon_days=horizon_days)

    forecast = Forecast(
        id=str(uuid4()),
        merchant_id=merchant_id,
        horizon_days=horizon_days,
        series_json=[p.model_dump(mode="json") for p in points],
        model_version=MODEL_VERSION,
    )
    repo = ForecastRepository(db)
    repo.create(forecast)
    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="FORECAST_GENERATED",
        entity_type="forecast",
        entity_id=forecast.id,
        payload={"merchant_id": merchant_id, "model_version": MODEL_VERSION},
    )
    db.commit()
    return ForecastOut(
        id=forecast.id,
        merchant_id=forecast.merchant_id,
        generated_at=forecast.generated_at,
        horizon_days=forecast.horizon_days,
        model_version=forecast.model_version,
        points=points,
    )
