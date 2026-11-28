"""Baseline and statistical forecast models (P2.3).

Every function has the same shape: `(train: pd.Series, horizon: int) -> np.ndarray`,
where `train` is one SKU's weekly `units_sold`, indexed by `week_start_date` and
already reindexed to the full weekly calendar with missing weeks filled with
0 (`docs/FORECAST_EXPERIMENT.md` §5, decided in P2.3 - a missing SKU-week is a
data defect, not a true zero, but a model needs a number and 0 is the least
arbitrary choice given no other information about that week).

`units_sold` is never negative, so every forecast is clipped at 0 before being
returned - Holt and Holt-Winters can otherwise extrapolate a downward trend
past zero, which is not a valid demand forecast.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing, Holt


def naive_forecast(train: pd.Series, horizon: int) -> np.ndarray:
    """Repeat the last observed week across the whole horizon.

    The standard "last period" baseline (see `.claude/skills/forecasting-validation`).
    A seasonal-naive baseline (repeat the same week one year back) is not
    computable here - it needs a full annual cycle behind every forecast
    origin, and this fixture only has 30 weeks total
    (`docs/FORECAST_EXPERIMENT.md` §3).
    """
    return np.full(horizon, float(train.iloc[-1]))


def _fit_and_forecast(fit_fn, horizon: int) -> np.ndarray:
    """Fit a statsmodels model and forecast, or fall back to NaN.

    A handful of SKU series will be too flat, too sparse or too short for a
    given model to converge (e.g. a constant series, or a training window
    shorter than Holt-Winters' minimum of two full seasonal cycles). That is
    a real property of this SKU/fold combination, worth surfacing as a
    missing result in the backtest table rather than crashing the whole
    evaluation over one problematic series.
    """
    try:
        forecast = fit_fn()
    except (ValueError, np.linalg.LinAlgError):
        return np.full(horizon, np.nan)
    return np.clip(np.asarray(forecast, dtype=float), 0, None)


def croston_forecast(train: pd.Series, horizon: int, *, alpha: float = 0.1) -> np.ndarray:
    """Croston's method (Croston, 1972) for intermittent demand.

    Unlike naive/Holt/Holt-Winters, this treats zero weeks as the expected
    norm for intermittent demand rather than noise to extrapolate through.
    It smooths two things separately — the **size** of demand when it
    occurs, and the **interval** (in weeks) between occurrences — then
    forecasts flat, for every week of the horizon, at `size / interval`.
    The first interval is counted from the start of the series to the
    first non-zero week (so a SKU that only starts selling late in its
    training window gets a long first interval, not an undefined one).

    `alpha=0.1` is a fixed literature default (Croston 1972), not optimised
    per SKU — tuning it per series on 13-17 training points would risk the
    same overfitting problem this method is meant to avoid.

    **Known limitation, disclosed rather than silently corrected:** classic
    Croston is a positively biased estimator (Syntetos & Boylan, 2001). The
    Syntetos-Boylan Approximation fixes this with a `(1 - alpha/2)` factor,
    but is not implemented here — this comparison uses the textbook method,
    not a corrected variant, so the bias is a property of the reported
    result, not hidden by it.
    """
    values = train.to_numpy(dtype=float)
    nonzero_weeks = np.flatnonzero(values)
    if len(nonzero_weeks) == 0:
        return np.zeros(horizon)

    intervals = np.diff(np.concatenate(([-1], nonzero_weeks)))
    sizes = values[nonzero_weeks]

    demand_size = sizes[0]
    demand_interval = float(intervals[0])
    for size, interval in zip(sizes[1:], intervals[1:]):
        demand_size += alpha * (size - demand_size)
        demand_interval += alpha * (interval - demand_interval)

    forecast_value = demand_size / demand_interval if demand_interval > 0 else 0.0
    return np.full(horizon, max(forecast_value, 0.0))


def holt_forecast(train: pd.Series, horizon: int) -> np.ndarray:
    """Holt's linear-trend exponential smoothing (additive trend, no season).

    Chosen over simple exponential smoothing because it can represent a
    gradual rise or fall in demand that a flat average cannot; chosen over a
    linear regression on the time index because it down-weights older
    observations instead of fitting all 13-17 training points equally,
    which matters when a short series has one noisy early week.
    """
    return _fit_and_forecast(
        lambda: Holt(train.to_numpy(), initialization_method="estimated")
        .fit(optimized=True)
        .forecast(horizon),
        horizon,
    )


def holt_winters_forecast(
    train: pd.Series, horizon: int, *, seasonal_periods: int = 4
) -> np.ndarray:
    """Holt-Winters exponential smoothing (additive trend and season).

    `seasonal_periods=4` is an **illustrative assumption, not a confirmed
    Alpiflow business rule** - no document in `docs/BUSINESS_RULES.md`
    defines a short demand cycle. It is the largest period that still
    leaves at least two full cycles inside the smallest backtest training
    window (13 weeks: `docs/FORECAST_EXPERIMENT.md` §3), loosely motivated
    by the "4-4-5" fiscal-month convention used in retail reporting. A true
    annual seasonal period (52 weeks) is not computable at all with 30
    weeks of history. This function exists to show, honestly, whether a
    seasonal model is stable on data this short - not to claim Alpiflow has
    a validated 4-week demand cycle.
    """
    return _fit_and_forecast(
        lambda: ExponentialSmoothing(
            train.to_numpy(),
            trend="add",
            seasonal="add",
            seasonal_periods=seasonal_periods,
            initialization_method="estimated",
        )
        .fit(optimized=True)
        .forecast(horizon),
        horizon,
    )
