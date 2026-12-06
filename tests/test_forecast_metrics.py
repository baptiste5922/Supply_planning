from __future__ import annotations

import math

import pandas as pd
import pytest

from supply_planning.forecasting.metrics import (
    mae,
    mse,
    r_squared,
    residual_std,
    rmse,
    rss,
    summarize_errors,
)


def test_mae_hand_calculated():
    assert mae([1, 2, 3], [1, 2, 4]) == pytest.approx(1 / 3)


def test_rmse_hand_calculated():
    # errors = [0, 0, -1] -> squared = [0, 0, 1] -> mean = 1/3 -> sqrt
    assert rmse([1, 2, 3], [1, 2, 4]) == pytest.approx(math.sqrt(1 / 3))


def test_mse_hand_calculated():
    assert mse([1, 2, 3], [1, 2, 4]) == pytest.approx(1 / 3)


def test_rss_is_unnormalised_sum_of_squared_errors():
    assert rss([1, 2, 3], [1, 2, 4]) == pytest.approx(1.0)


def test_r_squared_is_one_for_a_perfect_forecast():
    assert r_squared([1, 2, 3, 4], [1, 2, 3, 4]) == pytest.approx(1.0)


def test_r_squared_is_zero_when_forecast_is_the_mean():
    actual = [1, 2, 3, 4]
    forecast = [2.5, 2.5, 2.5, 2.5]
    assert r_squared(actual, forecast) == pytest.approx(0.0)


def test_r_squared_is_nan_for_a_constant_actual_series():
    assert math.isnan(r_squared([0, 0, 0, 0], [1, 2, 3, 4]))


def test_residual_std_ignores_a_constant_bias():
    # errors are [2, 2, 2] - a perfectly systematic, constant miss, zero spread.
    assert residual_std([3, 4, 5], [1, 2, 3]) == pytest.approx(0.0)


def test_residual_std_hand_calculated():
    # errors = [0, -2, 2] -> sample std (ddof=1) of [0, -2, 2]
    assert residual_std([1, 2, 3], [1, 4, 1]) == pytest.approx(2.0)


def test_summarize_errors_groups_correctly():
    results = pd.DataFrame(
        {
            "model": ["naive", "naive", "holt", "holt"],
            "actual": [1, 3, 1, 3],
            "forecast": [1, 1, 1, 3],
        }
    )
    summary = summarize_errors(results, ["model"]).set_index("model")
    assert summary.loc["naive", "n"] == 2
    assert summary.loc["naive", "mae"] == pytest.approx(1.0)  # errors 0, 2
    assert summary.loc["holt", "mae"] == pytest.approx(0.0)  # perfect forecast
