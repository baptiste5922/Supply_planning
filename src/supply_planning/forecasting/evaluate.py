"""Backtest harness tying `split.py` and `models.py` together (P2.3).

Runs every model over every `RollingOriginSplit` for every product and
returns one long-format table - one row per (fold, product, lead week,
model) - so `metrics.summarize_errors` can aggregate it however a question
needs (overall, by lead week, by family, by `was_stocked_out`), without this
module having to anticipate every grouping.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from supply_planning.forecasting.censoring import reconstruct_censored_weeks
from supply_planning.forecasting.split import RollingOriginSplit

ForecastFn = Callable[[pd.Series, int], np.ndarray]


def weekly_series_by_product(df: pd.DataFrame) -> dict[str, pd.Series]:
    """One `units_sold` series per `product_id`, indexed by `week_start_date`
    and reindexed to the full calendar present in `df` with missing weeks
    filled with 0 - the P2.3 decision for the one known missing SKU-week
    (`docs/FORECAST_EXPERIMENT.md` §5), applied uniformly rather than only to
    the specific SKU/week already known to be affected.
    """
    all_weeks = pd.Index(sorted(df["week_start_date"].unique()))
    series_by_product = {}
    for product_id, rows in df.groupby("product_id"):
        series_by_product[product_id] = rows.set_index("week_start_date")["units_sold"].reindex(
            all_weeks, fill_value=0
        )
    return series_by_product


def weekly_stocked_out_by_product(df: pd.DataFrame) -> dict[str, pd.Series]:
    """One `was_stocked_out` series per `product_id`, aligned to the exact
    same reindexed calendar as `weekly_series_by_product` - a week absent
    from `df` defaults to `False`, consistent with that function's own
    fill-with-0 default for the same missing week. Feeds
    `censoring.reconstruct_censored_weeks` (P2.7)."""
    all_weeks = pd.Index(sorted(df["week_start_date"].unique()))
    stocked_out_by_product = {}
    for product_id, rows in df.groupby("product_id"):
        stocked_out_by_product[product_id] = rows.set_index("week_start_date")[
            "was_stocked_out"
        ].reindex(all_weeks, fill_value=False)
    return stocked_out_by_product


def run_backtest(
    df: pd.DataFrame,
    splits: list[RollingOriginSplit],
    models: dict[str, ForecastFn],
) -> pd.DataFrame:
    """Fit and forecast every model, for every product, at every fold.

    `df` is the frame returned by `eda.demand.load_weekly_demand` - it must
    have `product_id`, `family`, `week_start_date`, `units_sold` and
    `was_stocked_out`. `was_stocked_out` in the result is the flag for the
    *forecasted* week, so error can be segmented by whether that week is
    already known to be unreliable (`docs/FORECAST_EXPERIMENT.md` §4) - it
    is never used as a model input for its own week.

    **P2.7:** a training window's own censored weeks are corrected via
    `censoring.reconstruct_censored_weeks` before any model is fit on it -
    see that module's docstring for the method and why it cannot leak
    future information. `actual_test` is never corrected - a forecast is
    still graded against what was really recorded, censored or not.
    """
    series_by_product = weekly_series_by_product(df)
    stocked_out_by_product = weekly_stocked_out_by_product(df)
    stocked_out_lookup = df.set_index(["product_id", "week_start_date"])["was_stocked_out"]
    family_lookup = df.drop_duplicates("product_id").set_index("product_id")["family"]

    rows: list[dict[str, object]] = []
    for split in splits:
        train_weeks = list(split.train_weeks)
        test_weeks = list(split.test_weeks)
        horizon = len(test_weeks)
        for product_id, series in series_by_product.items():
            train = series.loc[train_weeks]
            train = reconstruct_censored_weeks(
                train, stocked_out_by_product[product_id].loc[train_weeks]
            )
            actual_test = series.loc[test_weeks]
            for model_name, forecast_fn in models.items():
                forecast = forecast_fn(train, horizon)
                # strict=True: all four are exactly `horizon` long. A model
                # returning a shorter array is a bug we want raised here, not
                # silently evaluated on fewer weeks than it was asked for.
                for lead_week, week, actual_value, forecast_value in zip(
                    range(1, horizon + 1), test_weeks, actual_test, forecast, strict=True
                ):
                    rows.append(
                        {
                            "origin_week": split.origin_week,
                            "product_id": product_id,
                            "family": family_lookup[product_id],
                            "week_start_date": week,
                            "lead_week": lead_week,
                            "was_stocked_out": bool(
                                stocked_out_lookup.get((product_id, week), False)
                            ),
                            "model": model_name,
                            "actual": actual_value,
                            "forecast": forecast_value,
                        }
                    )
    return pd.DataFrame(rows)
