"""Pydantic schemas for Slow Week and Pilot simulators."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class SlowWeekRunRequest(BaseModel):
    """Parameters for running the Slow Week side-by-side comparison."""

    model_config = ConfigDict(extra="forbid")

    opening_cash_paise: int = Field(default=300_000, ge=0, le=50_000_000)
    restocking_threshold_paise: int = Field(default=150_000, ge=0, le=50_000_000)
    daily_cap_paise: int = Field(default=60_000, ge=10_000, le=1_000_000)
    repay_pct_bps: int = Field(default=1000, ge=100, le=5000)
    pause_threshold_paise: int = Field(default=120_000, ge=0, le=1_000_000)


class SlowWeekDayPoint(BaseModel):
    """Single day comparing Standard Fixed Installment vs Flex Line."""

    day_index: int
    sim_date: date
    settlement_paise: int
    is_slow_day: bool
    legacy_repayment_paise: int
    legacy_closing_cash_paise: int
    flex_repayment_paise: int
    flex_closing_cash_paise: int
    flex_paused: bool


class SlowWeekComparisonOut(BaseModel):
    """Full 7-day Slow Week side-by-side comparison."""

    is_synthetic: bool = True
    opening_cash_paise: int
    restocking_threshold_paise: int
    legacy_final_cash_paise: int
    flex_final_cash_paise: int
    cash_saved_paise: int
    legacy_days_below_restock: int
    flex_days_below_restock: int
    flex_paused_days: int
    days: list[SlowWeekDayPoint]


class PilotSimRequest(BaseModel):
    """Parameters for the randomized control vs Flex Line pilot simulation."""

    model_config = ConfigDict(extra="forbid")

    merchants_per_arm: int = Field(default=200, ge=20, le=1000)
    weeks: int = Field(default=8, ge=2, le=16)
    seed: int = Field(default=42)


class PilotArmMetrics(BaseModel):
    """Metrics for one arm (control vs Flex Line) of the simulated pilot."""

    merchants: int
    gap_window_acceptance_pct: float
    repeat_draw_rate_pct: float
    delinquency_30d_pct: float
    slow_week_survival_pct: float


class PilotSimOut(BaseModel):
    """Pilot simulator comparison output."""

    is_synthetic: bool = True
    weeks: int
    control: PilotArmMetrics
    flex_line: PilotArmMetrics
    kill_metric_triggered: bool
    summary: str
