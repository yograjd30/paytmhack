# Forecast Backtest Report (`seasonal-quantile-v1`)

Evaluation on synthetic merchant cohorts (120-day series, rolling 14-day horizons at days 70 and 90) vs naive 7-day trailing mean.

| Archetype | Merchants | Model MAE (₹) | Naive 7d MAE (₹) | MAE Reduction |
|---|---:|---:|---:|---:|
| kirana | 20 | 951.53 | 1125.60 | 15.47% |
| pharmacy | 20 | 833.54 | 987.36 | 15.58% |
| small_wholesale | 20 | 3123.93 | 3857.06 | 19.01% |
