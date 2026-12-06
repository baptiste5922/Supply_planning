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
    """
    return np.full(horizon, float(train.iloc[-1]))


def mean_forecast(train: pd.Series, horizon: int) -> np.ndarray:
    """Repeat the training window's own mean across the whole horizon
    (the classic "average method" baseline).

    Added to test a specific hypothesis raised by `notebooks/PACK_exploration.ipynb`:
    `PACK` shows no linear trend (R² ≈ 0.0007), no detectable autocorrelation at any
    lag including the 52-week seasonal one, and is not actually intermittent (97.9%
    of consecutive weeks both have sales) - it looks like noise around a stable,
    SKU-specific mean. Every other model here assumes some structure that exploration
    found no evidence of on `PACK` specifically: `holt`/`holt_winters_52` extrapolate a
    trend/season that is not there, `naive` anchors on one (noisy) last observation
    instead of averaging it away, and `croston` assumes zero weeks are the norm. If
    `PACK` truly is close to white noise, the training mean is the best constant
    forecast available, and - unlike `naive`'s single last value - it is exactly the
    reference point P2.3's own R² is measured against (`metrics.r_squared`'s TSS term),
    so a correct mean forecast should push `PACK`'s R² towards 0 rather than leaving it
    deeply negative.
    """
    return np.full(horizon, float(train.mean()))


def seasonal_naive_forecast(
    train: pd.Series, horizon: int, *, season_length: int = 52
) -> np.ndarray:
    """Repeat each horizon week's value from exactly `season_length` weeks
    earlier (the standard seasonal-naive baseline).

    Not computable at all with the original 30-week fixture (`docs/
    FORECAST_EXPERIMENT.md` §3, pre-P2.6) - needed a full annual cycle
    behind the forecast origin, which did not exist. P2.6's extended
    208-week history makes this a real, testable baseline for the first
    time. Returns `NaN` rather than raising when `train` is shorter than
    `season_length` - a legitimate "not enough history yet" state, same
    convention as `holt_winters_forecast`'s fit failures.
    """
    if len(train) < season_length:
        return np.full(horizon, np.nan)
    values = train.to_numpy(dtype=float)
    last_season = values[-season_length:]
    reps = int(np.ceil(horizon / season_length))
    return np.tile(last_season, reps)[:horizon]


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
    # Both arrays are len(nonzero_weeks) by construction above.
    for size, interval in zip(sizes[1:], intervals[1:], strict=True):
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
        lambda: (
            Holt(train.to_numpy(), initialization_method="estimated")
            .fit(optimized=True)
            .forecast(horizon)
        ),
        horizon,
    )


def holt_winters_forecast(
    train: pd.Series, horizon: int, *, seasonal_periods: int = 52
) -> np.ndarray:
    """Holt-Winters exponential smoothing (additive trend and season).

    `seasonal_periods=52` (a real annual retail cycle) is the default as of
    P2.6, now that the extended 208-week history gives every backtest fold
    at least two full annual cycles of training data - the actual minimum
    `ExponentialSmoothing` needs to fit a seasonal component at all. Before
    P2.6, this fixture only had 30 weeks total and `seasonal_periods=4` was
    used instead, explicitly labelled an **illustrative assumption, not a
    confirmed Alpiflow business rule** (no document defines a short demand
    cycle) - kept available by passing `seasonal_periods=4` explicitly, for
    comparison, but no longer the default now that the real thing is
    testable.
    """
    return _fit_and_forecast(
        lambda: (
            ExponentialSmoothing(
                train.to_numpy(),
                trend="add",
                seasonal="add",
                seasonal_periods=seasonal_periods,
                initialization_method="estimated",
            )
            .fit(optimized=True)
            .forecast(horizon)
        ),
        horizon,
    )


def polynomial_forecast(train: pd.Series, horizon: int, *, degree: int = 2) -> np.ndarray:
    """Least-squares polynomial regression on the time index, extrapolated.

    Added in P2.6 to answer, empirically rather than by argument, a user
    question raised after looking at the P2.3 model comparison ("would
    polynomial regression not be more accurate?"). The predicted answer was
    no, for a specific, checkable reason: forecasting the next `horizon`
    weeks is pure **extrapolation** beyond the fitted range, and a
    polynomial of degree >= 2 has no damping mechanism there (unlike Holt's
    exponential smoothing) - it is free to diverge arbitrarily
    (Runge's-phenomenon-style behaviour), and `degree + 1` parameters fit by
    ordinary least squares have no protection against overfitting a short,
    noisy training window either. This function exists so that divergence,
    if it happens, shows up as a real number in the backtest - not as an
    assumption. `NaN` is returned if the fit itself fails (e.g. a constant
    series with `degree >= 1`, a singular design matrix) rather than
    raising, same convention as the other models here.
    """
    try:
        coefficients = np.polyfit(np.arange(len(train)), train.to_numpy(dtype=float), degree)
    except (np.linalg.LinAlgError, ValueError):
        return np.full(horizon, np.nan)
    future_x = np.arange(len(train), len(train) + horizon)
    forecast = np.polyval(coefficients, future_x)
    return np.clip(forecast, 0, None)
