"""Forecast error metrics (P2.3).

MAE and RMSE are the metrics the roadmap acceptance criteria require and the
primary ones this project reports. MAPE is deliberately not provided here:
with `units_sold` zero for a large share of SKU-weeks (intermittent demand,
`docs/SESSION_LOG.md` P2.1 entry), a MAPE's denominator is zero or near-zero
for many rows, making it undefined or dominated by a handful of extreme
percentages - exactly the caveat the roadmap flags ("MAPE is used only with
caveats if relevant"). MSE/RSS/R² are included as supplementary diagnostics
on request, with the same caveat restated at `r_squared`: pooling across SKUs
of very different scale and zero-heaviness makes a single aggregate R² hard
to interpret on its own, so it is reported alongside MAE/RMSE, never instead
of them.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _errors(actual: np.ndarray, forecast: np.ndarray) -> np.ndarray:
    actual = np.asarray(actual, dtype=float)
    forecast = np.asarray(forecast, dtype=float)
    return actual - forecast


def mae(actual: np.ndarray, forecast: np.ndarray) -> float:
    return float(np.nanmean(np.abs(_errors(actual, forecast))))


def mse(actual: np.ndarray, forecast: np.ndarray) -> float:
    return float(np.nanmean(_errors(actual, forecast) ** 2))


def rmse(actual: np.ndarray, forecast: np.ndarray) -> float:
    return float(np.sqrt(mse(actual, forecast)))


def rss(actual: np.ndarray, forecast: np.ndarray) -> float:
    """Residual sum of squares - unnormalised, so it grows with sample size
    and is only comparable across groups of the same row count."""
    return float(np.nansum(_errors(actual, forecast) ** 2))


def r_squared(actual: np.ndarray, forecast: np.ndarray) -> float:
    """1 - RSS/TSS. Returns NaN when `actual` has zero variance (a constant
    series, e.g. a SKU with 0 sales every week in the test window) - TSS is
    0 and R² is undefined, not 0 or 1."""
    actual = np.asarray(actual, dtype=float)
    total_variance = np.nansum((actual - np.nanmean(actual)) ** 2)
    if total_variance == 0:
        return float("nan")
    return float(1 - rss(actual, forecast) / total_variance)


def residual_std(actual: np.ndarray, forecast: np.ndarray) -> float:
    """Sample standard deviation (`ddof=1`) of `actual - forecast`, around
    the residual's *own* mean - not RMSE, which is the root mean *squared*
    error around zero and so conflates a systematic bias with unpredictable
    spread. Added for safety-stock sizing (`planning/safety_stock.py`): a
    safety buffer should cover the random, unpredictable part of forecast
    error, not a correctable average miss - `residual_std` isolates that,
    `rmse` does not."""
    return float(np.nanstd(_errors(actual, forecast), ddof=1))


_METRICS = {
    "mae": mae,
    "rmse": rmse,
    "mse": mse,
    "rss": rss,
    "residual_std": residual_std,
    "r_squared": r_squared,
}


def summarize_errors(results: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """One row per group in `group_cols`, with `n` (row count) and every
    metric in `_METRICS` computed on that group's `actual`/`forecast`
    columns. `results` is the long-format backtest table produced by
    `evaluate.run_backtest`.
    """
    rows = []
    for group_key, group_rows in results.groupby(group_cols):
        group_key = group_key if isinstance(group_key, tuple) else (group_key,)
        row = dict(zip(group_cols, group_key, strict=True))
        row["n"] = len(group_rows)
        for metric_name, metric_fn in _METRICS.items():
            row[metric_name] = metric_fn(group_rows["actual"], group_rows["forecast"])
        rows.append(row)
    return pd.DataFrame(rows)
