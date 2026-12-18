"""Rolling-origin backtest comparing seasonal-quantile-v1 vs naive 7-day mean."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import mean

from app.modules.forecasting.service import compute_seasonal_quantile_forecast
from ml.simulate.settlements import (
    MerchantArchetype,
    generate_settlement_series,
)


@dataclass(frozen=True, slots=True)
class ArchetypeBacktestResult:
    """Backtest error summary for one merchant archetype."""

    archetype: str
    merchants_tested: int
    model_mae_paise: float
    naive_mae_paise: float
    improvement_pct: float


def run_backtest(*, merchants_per_archetype: int = 20) -> list[ArchetypeBacktestResult]:
    """Evaluate 14-day forecast MAE across synthetic cohorts vs naive 7-day mean."""
    results: list[ArchetypeBacktestResult] = []
    start = date(2026, 1, 1)

    for arch_idx, archetype in enumerate(MerchantArchetype):
        model_errors: list[float] = []
        naive_errors: list[float] = []

        for m_idx in range(merchants_per_archetype):
            seed = 1000 + arch_idx * 100 + m_idx
            series = generate_settlement_series(
                merchant_id=f"bt-{archetype.value}-{m_idx}",
                archetype=archetype,
                start_date=start,
                days=120,
                seed=seed,
            )
            # Rolling origins at day 70 and day 90
            for cutoff in (70, 90):
                train = [(s.settlement_date, int(s.amount_paise)) for s in series[:cutoff]]
                actuals = [int(s.amount_paise) for s in series[cutoff : cutoff + 14]]
                preds = compute_seasonal_quantile_forecast(train, horizon_days=14)
                naive_pred = mean(amt for _, amt in train[-7:])

                for pred, actual in zip(preds, actuals, strict=True):
                    model_errors.append(abs(pred.p50_paise - actual))
                    naive_errors.append(abs(naive_pred - actual))

        m_mae = mean(model_errors)
        n_mae = mean(naive_errors)
        improvement = ((n_mae - m_mae) / n_mae) * 100.0 if n_mae > 0 else 0.0
        results.append(
            ArchetypeBacktestResult(
                archetype=archetype.value,
                merchants_tested=merchants_per_archetype,
                model_mae_paise=round(m_mae, 2),
                naive_mae_paise=round(n_mae, 2),
                improvement_pct=round(improvement, 2),
            )
        )
    return results


def write_backtest_report(output_path: Path) -> list[ArchetypeBacktestResult]:
    """Run backtest and write markdown report."""
    results = run_backtest()
    lines = [
        "# Forecast Backtest Report (`seasonal-quantile-v1`)",
        "",
        "Evaluation on synthetic merchant cohorts (120-day series, rolling 14-day horizons "
        "at days 70 and 90) vs naive 7-day trailing mean.",
        "",
        "| Archetype | Merchants | Model MAE (₹) | Naive 7d MAE (₹) | MAE Reduction |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(
            f"| {r.archetype} | {r.merchants_tested} | "
            f"{r.model_mae_paise / 100:.2f} | {r.naive_mae_paise / 100:.2f} | "
            f"{r.improvement_pct:.2f}% |"
        )
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    report_path = Path(__file__).parent / "backtest_report.md"
    write_backtest_report(report_path)
