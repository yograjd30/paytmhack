"""Demo simulator HTTP router (non-production only)."""

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.deps import AuthenticatedActor, get_current_actor
from app.core.errors import AppError
from app.modules.demo.schemas import (
    PilotSimOut,
    PilotSimRequest,
    SlowWeekComparisonOut,
    SlowWeekRunRequest,
)
from app.modules.demo.service import run_pilot_simulation, run_slow_week_comparison

router = APIRouter(prefix="/api/v1/demo", tags=["demo"])


def _ensure_non_production() -> None:
    if get_settings().app_env == "production":
        raise AppError(
            code="FORBIDDEN",
            message="Demo endpoints are disabled in production.",
            status_code=403,
        )


@router.post("/slow-week/run", response_model=SlowWeekComparisonOut)
def demo_slow_week(
    body: SlowWeekRunRequest,
    _actor: AuthenticatedActor = Depends(get_current_actor),
) -> SlowWeekComparisonOut:
    """Run the 7-day Slow Week side-by-side comparison (synthetic data)."""
    _ensure_non_production()
    return run_slow_week_comparison(body)


@router.post("/pilot/run", response_model=PilotSimOut)
def demo_pilot(
    body: PilotSimRequest,
    _actor: AuthenticatedActor = Depends(get_current_actor),
) -> PilotSimOut:
    """Run the simulated randomized control vs Flex Line pilot."""
    _ensure_non_production()
    return run_pilot_simulation(
        merchants_per_arm=body.merchants_per_arm,
        weeks=body.weeks,
        seed=body.seed,
    )
