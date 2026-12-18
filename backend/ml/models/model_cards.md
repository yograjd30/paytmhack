# Flex Line Model Cards

## 1. `seasonal-quantile-v1` (Cash-Flow Forecaster)
- **Purpose:** Forecast 14-day daily UPI settlement distributions (`p10`, `p50`, `p90`) in integer paise.
- **Training/Calibration Data:** Synthetic daily settlement series across `kirana`, `pharmacy`, and `small_wholesale` archetypes (`ml/simulate/settlements.py`). Zero real merchant data.
- **Features:** Trailing 28-day EWMA level, day-of-week seasonal index, empirical residual quantiles. No PII.
- **Metrics:** Evaluated via rolling-origin backtest against naive 7-day mean (`ml/evaluate/backtest.py`).
- **Limits:** Assumes stationarity over 14-day horizon; sudden unmodeled macro shocks widen uncertainty bands.
- **Tier:** Tier 2 (Advisory input to deterministic gap detector).

## 2. `flex-risk-logit-v1` (Behavioural Risk Scorer)
- **Purpose:** Score merchant credit risk using aggregate settlement behaviour (no PII) to support policy-bounded micro-draw decisions.
- **Features:** `median_daily_paise`, `coeff_of_variation`, `shock_day_ratio`, `history_days`. No demographics, contacts, SMS, or device data.
- **Explainability:** Deterministic linear log-odds contributions mapped to human-readable reason codes (e.g., `HEALTHY_MEDIAN_TURNOVER`, `HIGH_WEEKDAY_STABILITY`, `ELEVATED_VOLATILITY`).
- **Limits:** Calibrated on synthetic cohorts; must be paired with hard policy rules and human kill-switch oversight.
- **Tier:** Tier 1 (Credit decisioning support; fail-closed on error; overridden by kill switch).
