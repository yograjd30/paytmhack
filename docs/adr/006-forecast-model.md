# ADR-006: Seasonal Quantile Forecasting Model

- **Status:** Accepted
- **Date:** 2026-12-18

## Context
Flex Line needs 14-day settlement forecasts with uncertainty bands (`p10`, `p50`, `p90`) in integer paise for merchants with 30–365 days of history. Heavy deep-learning models are opaque, slow to train on small per-merchant series, and harder to explain or debug under hackathon constraints.

## Decision
We use a **seasonal weekday + recency-weighted trend decomposition with empirical residual quantiles** (`seasonal-quantile-v1`):
1. Estimate each merchant's baseline daily level using an exponentially weighted moving average (EWMA) over the recent 28 days.
2. Estimate day-of-week seasonal multipliers (`Mon..Sun`) clipped to safe bounds `[0.4, 1.8]` from historical ratios.
3. Compute out-of-sample/in-sample residual quantiles (`q10`, `q50`, `q90`) scaled by horizon uncertainty (`sqrt(1 + h/14)`).
4. Produce integer-paise `p10 <= p50 <= p90` series for 14 days.

## Consequences
- **Positive:** Sub-millisecond inference per merchant, zero external binary/GPU dependencies, deterministic and explainable, and beats a naive 7-day flat mean baseline in backtests across all three merchant archetypes.
- **Negative:** Does not capture one-off external calendar events unless explicit festival features are added later (can be layered with LightGBM in a future version).
