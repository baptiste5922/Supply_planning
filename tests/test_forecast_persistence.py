from __future__ import annotations

import math
from datetime import UTC, date, datetime

import pandas as pd

from supply_planning.forecasting.persistence import _backtest_rows, _scenario_rows

_COMPUTED_AT = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def test_backtest_rows_converts_timestamps_to_plain_date():
    results = pd.DataFrame(
        {
            "origin_week": [pd.Timestamp("2026-06-22")],
            "product_id": ["FOOT-01-38"],
            "family": ["FOOT"],
            "week_start_date": [pd.Timestamp("2026-06-29")],
            "lead_week": [1],
            "was_stocked_out": [False],
            "model": ["naive"],
            "actual": [10],
            "forecast": [12.0],
        }
    )
    rows = _backtest_rows(results, computed_at=_COMPUTED_AT)
    assert len(rows) == 1
    row = rows[0]
    assert row["origin_week"] == date(2026, 6, 22)
    assert type(row["origin_week"]) is date
    assert row["week_start_date"] == date(2026, 6, 29)
    assert row["forecast_units"] == 12.0
    assert row["computed_at"] == _COMPUTED_AT


def test_backtest_rows_converts_nan_forecast_to_none():
    results = pd.DataFrame(
        {
            "origin_week": [pd.Timestamp("2026-06-22")],
            "product_id": ["P1"],
            "family": ["PACK"],
            "week_start_date": [pd.Timestamp("2026-06-29")],
            "lead_week": [1],
            "was_stocked_out": [False],
            "model": ["holt_winters"],
            "actual": [0],
            "forecast": [math.nan],
        }
    )
    rows = _backtest_rows(results, computed_at=_COMPUTED_AT)
    assert rows[0]["forecast_units"] is None


def test_scenario_rows_handles_missing_shortage_week_and_feasibility():
    outcomes = pd.DataFrame(
        {
            "scenario": ["naive"],
            "product_id": ["P1"],
            "family": ["NUTRI"],
            "has_shortage": [False],
            "shortage_week": [None],
            "shortage_units": [0],
            "proposed_quantity": [0],
            "is_feasible": [None],
            "missing_lead_time": [False],
        }
    )
    rows = _scenario_rows(
        outcomes, planning_origin_date=date(2026, 6, 22), computed_at=_COMPUTED_AT
    )
    assert len(rows) == 1
    row = rows[0]
    assert row["shortage_week"] is None
    assert row["is_feasible"] is None
    assert row["planning_origin_date"] == date(2026, 6, 22)


def test_scenario_rows_preserves_real_values():
    outcomes = pd.DataFrame(
        {
            "scenario": ["oracle"],
            "product_id": ["NUTRI-001"],
            "family": ["NUTRI"],
            "has_shortage": [True],
            "shortage_week": [3],
            "shortage_units": [45],
            "proposed_quantity": [100],
            "is_feasible": [True],
            "missing_lead_time": [False],
        }
    )
    rows = _scenario_rows(
        outcomes, planning_origin_date=date(2026, 6, 22), computed_at=_COMPUTED_AT
    )
    row = rows[0]
    assert row["shortage_week"] == 3
    assert row["is_feasible"] is True
    assert row["proposed_quantity"] == 100
