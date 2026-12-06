from __future__ import annotations

import numpy as np
import pandas as pd

from supply_planning.forecasting.evaluate import run_backtest, weekly_series_by_product
from supply_planning.forecasting.split import rolling_origin_splits

WEEKS = pd.date_range("2026-01-05", periods=10, freq="W-MON")


def _toy_df() -> pd.DataFrame:
    rows = []
    for product_id, family, base in [("P1", "FOOT", 10), ("P2", "APPAREL", 5)]:
        for i, week in enumerate(WEEKS):
            if product_id == "P2" and i == 3:
                continue  # missing SKU-week, like APPAREL-001
            rows.append(
                {
                    "product_id": product_id,
                    "family": family,
                    "week_start_date": week,
                    "units_sold": base + i,
                    "was_stocked_out": i == 7,
                }
            )
    return pd.DataFrame(rows)


def test_weekly_series_by_product_fills_missing_week_with_zero():
    series_by_product = weekly_series_by_product(_toy_df())
    assert len(series_by_product["P2"]) == 10
    assert series_by_product["P2"].loc[WEEKS[3]] == 0


def test_run_backtest_shape_and_columns():
    df = _toy_df()
    splits = rolling_origin_splits(WEEKS, horizon=3, min_train_weeks=5, step=1)
    models = {"naive": lambda train, horizon: np.full(horizon, train.iloc[-1])}
    results = run_backtest(df, splits, models)

    n_products = 2
    n_models = 1
    horizon = 3
    expected_rows = len(splits) * n_products * n_models * horizon
    assert len(results) == expected_rows
    assert set(results.columns) == {
        "origin_week",
        "product_id",
        "family",
        "week_start_date",
        "lead_week",
        "was_stocked_out",
        "model",
        "actual",
        "forecast",
    }
    assert sorted(results["lead_week"].unique()) == [1, 2, 3]


def test_run_backtest_naive_forecast_matches_last_training_value():
    df = _toy_df()
    splits = rolling_origin_splits(WEEKS, horizon=3, min_train_weeks=5, step=1)
    models = {"naive": lambda train, horizon: np.full(horizon, train.iloc[-1])}
    results = run_backtest(df, splits, models)

    first_split = splits[0]
    last_train_value = weekly_series_by_product(df)["P1"].loc[first_split.train_weeks[-1]]
    rows = results[
        (results["product_id"] == "P1") & (results["origin_week"] == first_split.origin_week)
    ]
    assert (rows["forecast"] == last_train_value).all()


def test_run_backtest_carries_was_stocked_out_for_the_forecasted_week():
    df = _toy_df()
    splits = rolling_origin_splits(WEEKS, horizon=3, min_train_weeks=5, step=1)
    models = {"naive": lambda train, horizon: np.full(horizon, train.iloc[-1])}
    results = run_backtest(df, splits, models)

    stocked_out_week = WEEKS[7]
    rows = results[
        (results["product_id"] == "P1") & (results["week_start_date"] == stocked_out_week)
    ]
    assert (rows["was_stocked_out"]).all()
