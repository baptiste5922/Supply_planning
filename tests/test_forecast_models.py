from __future__ import annotations

import numpy as np
import pandas as pd

from supply_planning.forecasting.models import (
    croston_forecast,
    holt_forecast,
    holt_winters_forecast,
    mean_forecast,
    naive_forecast,
    polynomial_forecast,
    seasonal_naive_forecast,
)


def _series(values: list[float]) -> pd.Series:
    index = pd.date_range("2026-01-05", periods=len(values), freq="W-MON")
    return pd.Series(values, index=index)


def test_naive_repeats_last_value():
    train = _series([1, 2, 3])
    forecast = naive_forecast(train, horizon=4)
    assert list(forecast) == [3.0, 3.0, 3.0, 3.0]


def test_mean_repeats_the_training_average():
    train = _series([1, 2, 3, 4])
    forecast = mean_forecast(train, horizon=3)
    assert list(forecast) == [2.5, 2.5, 2.5]


def test_holt_extrapolates_a_linear_trend():
    train = _series([float(i) for i in range(1, 11)])  # 1..10
    forecast = holt_forecast(train, horizon=3)
    assert len(forecast) == 3
    assert np.allclose(forecast, [11, 12, 13], atol=0.5)


def test_holt_clips_negative_forecasts_to_zero():
    train = _series([10, 8, 6, 4, 2])
    forecast = holt_forecast(train, horizon=5)
    assert (forecast >= 0).all()


def test_holt_winters_learns_a_four_week_spike_position():
    # 4 full cycles of a sharp spike every 4th week.
    train = _series([0, 10, 0, 0] * 4)
    forecast = holt_winters_forecast(train, horizon=4, seasonal_periods=4)
    assert len(forecast) == 4
    assert np.argmax(forecast) == 1  # the spike lands on the 2nd week of each cycle


def test_holt_winters_clips_negative_forecasts_to_zero():
    train = _series([10, 1, 10, 1] * 4)
    forecast = holt_winters_forecast(train, horizon=4, seasonal_periods=4)
    assert (forecast >= 0).all()


def test_holt_winters_returns_nan_when_training_window_too_short():
    # seasonal_periods=4 needs at least 2 full cycles (8 weeks); 5 is too few.
    train = _series([1, 2, 3, 2, 1])
    forecast = holt_winters_forecast(train, horizon=3, seasonal_periods=4)
    assert len(forecast) == 3
    assert np.isnan(forecast).all()


def test_croston_matches_hand_calculation():
    # Non-zero weeks at indices 2 (value 4), 4 (value 2), 7 (value 6).
    # intervals = [3, 2, 3], sizes = [4, 2, 6]; alpha=0.5:
    #   init: demand_size=4, demand_interval=3
    #   step1 (size=2, interval=2): demand_size=3.0, demand_interval=2.5
    #   step2 (size=6, interval=3): demand_size=4.5, demand_interval=2.75
    #   forecast = 4.5 / 2.75 = 1.636363...
    train = _series([0, 0, 4, 0, 2, 0, 0, 6])
    forecast = croston_forecast(train, horizon=3, alpha=0.5)
    assert len(forecast) == 3
    assert np.allclose(forecast, 4.5 / 2.75)


def test_croston_returns_zero_for_an_all_zero_series():
    train = _series([0, 0, 0, 0])
    forecast = croston_forecast(train, horizon=3)
    assert list(forecast) == [0.0, 0.0, 0.0]


def test_croston_handles_a_single_nonzero_observation():
    train = _series([0, 0, 5, 0])
    forecast = croston_forecast(train, horizon=2, alpha=0.5)
    # one non-zero at index 2 -> interval = 2 - (-1) = 3, size = 5
    assert np.allclose(forecast, 5 / 3)


def test_seasonal_naive_repeats_the_matching_week_from_one_season_back():
    # season_length=4: weeks 8..11 should repeat weeks 4..7 (the last full season).
    train = _series([0, 1, 2, 3, 10, 11, 12, 13, 20, 21, 22, 23])
    forecast = seasonal_naive_forecast(train, horizon=4, season_length=4)
    assert list(forecast) == [20.0, 21.0, 22.0, 23.0]


def test_seasonal_naive_returns_nan_when_training_window_too_short():
    train = _series([1, 2, 3])
    forecast = seasonal_naive_forecast(train, horizon=2, season_length=4)
    assert len(forecast) == 2
    assert np.isnan(forecast).all()


def test_polynomial_degree_one_extrapolates_a_perfect_line():
    train = _series([float(i) for i in range(10)])  # 0..9
    forecast = polynomial_forecast(train, horizon=3, degree=1)
    assert np.allclose(forecast, [10, 11, 12], atol=1e-6)


def test_polynomial_degree_two_extrapolates_a_perfect_parabola():
    train = _series([float(i * i) for i in range(10)])  # 0,1,4,...,81
    forecast = polynomial_forecast(train, horizon=3, degree=2)
    assert np.allclose(forecast, [100, 121, 144], atol=1e-3)


def test_polynomial_clips_negative_forecasts_to_zero():
    train = _series([10.0, 8.0, 6.0, 4.0, 2.0])  # extrapolates below zero
    forecast = polynomial_forecast(train, horizon=5, degree=1)
    assert (forecast >= 0).all()


def test_polynomial_returns_nan_on_a_degenerate_fit():
    # One training point cannot support a degree-2 fit.
    train = _series([5.0])
    forecast = polynomial_forecast(train, horizon=2, degree=2)
    assert len(forecast) == 2
    assert np.isnan(forecast).all()
