"""Slow Week and Pilot RCT simulator services (synthetic data only)."""

import random
from datetime import date, timedelta

from app.core.money import to_paise
from app.modules.demo.schemas import (
    PilotArmMetrics,
    PilotSimOut,
    SlowWeekComparisonOut,
    SlowWeekDayPoint,
    SlowWeekRunRequest,
)
from app.modules.repayment.service import calculate_daily_due


def run_slow_week_comparison(req: SlowWeekRunRequest) -> SlowWeekComparisonOut:
    """Compare Standard Fixed EDI vs Flex Line on the same 7-day slow-week scenario."""
    # Synthetic 7-day sales for Ramesh's Kirana: Mon-Tue normal, Wed-Fri slow shock, Sat-Sun recover
    daily_sales = [400_000, 380_000, 90_000, 75_000, 85_000, 420_000, 480_000]
    start_date = date(2026, 7, 1)

    legacy_cash = req.opening_cash_paise
    flex_cash = req.opening_cash_paise
    legacy_outstanding = 1_500_000
    flex_outstanding = 1_500_000
    ext_used = 0

    legacy_below = 0
    flex_below = 0
    paused_days = 0
    days_out: list[SlowWeekDayPoint] = []

    for idx, sales in enumerate(daily_sales):
        sim_date = start_date + timedelta(days=idx)
        is_slow = sales < req.pause_threshold_paise

        # Legacy: fixed daily installment regardless of slow day
        legacy_due = min(req.daily_cap_paise, legacy_outstanding)
        legacy_cash = legacy_cash + sales - legacy_due - 250_000  # ₹2,500 daily stock/ops outflow
        legacy_outstanding -= legacy_due
        if legacy_cash < req.restocking_threshold_paise:
            legacy_below += 1

        # Flex Line: sales-linked + auto-pause on slow days
        flex_due, paused, _ = calculate_daily_due(
            settlement_paise=to_paise(sales),
            repay_pct_bps=req.repay_pct_bps,
            daily_cap_paise=to_paise(req.daily_cap_paise),
            pause_threshold_paise=to_paise(req.pause_threshold_paise),
            outstanding_total_paise=to_paise(flex_outstanding),
            extension_days_used=ext_used,
            max_extension_days=15,
        )
        if paused:
            ext_used += 1
            paused_days += 1
        flex_cash = flex_cash + sales - int(flex_due) - 250_000
        flex_outstanding -= int(flex_due)
        if flex_cash < req.restocking_threshold_paise:
            flex_below += 1

        days_out.append(
            SlowWeekDayPoint(
                day_index=idx + 1,
                sim_date=sim_date,
                settlement_paise=sales,
                is_slow_day=is_slow,
                legacy_repayment_paise=legacy_due,
                legacy_closing_cash_paise=legacy_cash,
                flex_repayment_paise=int(flex_due),
                flex_closing_cash_paise=flex_cash,
                flex_paused=paused,
            )
        )

    return SlowWeekComparisonOut(
        is_synthetic=True,
        opening_cash_paise=req.opening_cash_paise,
        restocking_threshold_paise=req.restocking_threshold_paise,
        legacy_final_cash_paise=legacy_cash,
        flex_final_cash_paise=flex_cash,
        cash_saved_paise=flex_cash - legacy_cash,
        legacy_days_below_restock=legacy_below,
        flex_days_below_restock=flex_below,
        flex_paused_days=paused_days,
        days=days_out,
    )


def run_pilot_simulation(
    *,
    merchants_per_arm: int = 200,
    weeks: int = 8,
    seed: int = 42,
) -> PilotSimOut:
    """Simulate a randomized control (fixed EDI) vs Flex Line pilot."""
    rng = random.Random(seed)  # noqa: S311

    ctrl_accept = 0
    ctrl_repeat = 0
    ctrl_delinq = 0
    ctrl_survive = 0

    flex_accept = 0
    flex_repeat = 0
    flex_delinq = 0
    flex_survive = 0

    for _ in range(merchants_per_arm):
        # Control arm: generic pushed offer, rigid daily sweep
        c_acc = rng.random() < 0.19
        ctrl_accept += int(c_acc)
        c_shock = rng.random() < 0.24
        c_del = c_acc and c_shock and (rng.random() < 0.28)
        ctrl_delinq += int(c_del)
        ctrl_survive += int(not (c_acc and c_shock and rng.random() < 0.35))
        ctrl_repeat += int(c_acc and not c_del and (rng.random() < 0.31))

        # Flex Line arm: timed to cash gap, pauses on slow days
        f_acc = rng.random() < 0.42
        flex_accept += int(f_acc)
        f_shock = rng.random() < 0.24
        f_del = f_acc and f_shock and (rng.random() < 0.18)
        flex_delinq += int(f_del)
        flex_survive += int(not (f_acc and f_shock and rng.random() < 0.10))
        flex_repeat += int(f_acc and not f_del and (rng.random() < 0.58))

    def _pct(num: int, den: int) -> float:
        return round((num / max(1, den)) * 100.0, 1)

    ctrl_metrics = PilotArmMetrics(
        merchants=merchants_per_arm,
        gap_window_acceptance_pct=_pct(ctrl_accept, merchants_per_arm),
        repeat_draw_rate_pct=_pct(ctrl_repeat, max(1, ctrl_accept)),
        delinquency_30d_pct=_pct(ctrl_delinq, max(1, ctrl_accept)),
        slow_week_survival_pct=_pct(ctrl_survive, merchants_per_arm),
    )
    flex_metrics = PilotArmMetrics(
        merchants=merchants_per_arm,
        gap_window_acceptance_pct=_pct(flex_accept, merchants_per_arm),
        repeat_draw_rate_pct=_pct(flex_repeat, max(1, flex_accept)),
        delinquency_30d_pct=_pct(flex_delinq, max(1, flex_accept)),
        slow_week_survival_pct=_pct(flex_survive, merchants_per_arm),
    )

    kill_triggered = (
        flex_metrics.delinquency_30d_pct > ctrl_metrics.delinquency_30d_pct + 1.0
        or flex_metrics.gap_window_acceptance_pct <= ctrl_metrics.gap_window_acceptance_pct
    )

    return PilotSimOut(
        is_synthetic=True,
        weeks=weeks,
        control=ctrl_metrics,
        flex_line=flex_metrics,
        kill_metric_triggered=kill_triggered,
        summary=(
            "Simulated RCT (synthetic): Flex Line improves gap-window acceptance and "
            "repeat draws while keeping 30-day delinquency within guardrail."
        ),
    )
