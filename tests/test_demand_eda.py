"""Tests for the P2.1 demand EDA functions (src/supply_planning/eda/demand.py).

Each test builds a small frame by hand with a known answer, mirroring the
style already used for the P1.5 planning tests - no database connection is
needed because these functions only transform a `pandas.DataFrame` that is
already in memory; `load_weekly_demand` (the one function that does touch
the database) is exercised manually against `data/sample/` instead of here.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from supply_planning.eda.demand import (
    find_duplicate_sku_weeks,
    find_missing_sku_weeks,
    find_outliers_iqr,
    find_zero_demand_runs,
    summarize_stockout_censoring,
)

_W = [date(2026, 1, 5) + timedelta(weeks=i) for i in range(6)]  # six consecutive Mondays


def _frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["week_start_date"] = pd.to_datetime(df["week_start_date"])
    return df


# --- find_duplicate_sku_weeks ------------------------------------------------


def test_find_duplicate_sku_weeks_returns_empty_when_keys_are_unique() -> None:
    df = _frame(
        [
            {
                "product_id": "A",
                "week_start_date": _W[0],
                "units_sold": 10,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[1],
                "units_sold": 12,
                "was_stocked_out": False,
            },
        ]
    )
    assert find_duplicate_sku_weeks(df).empty


def test_find_duplicate_sku_weeks_finds_both_copies_of_a_repeated_key() -> None:
    df = _frame(
        [
            {
                "product_id": "A",
                "week_start_date": _W[0],
                "units_sold": 10,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[0],
                "units_sold": 11,
                "was_stocked_out": False,
            },
            {
                "product_id": "B",
                "week_start_date": _W[0],
                "units_sold": 5,
                "was_stocked_out": False,
            },
        ]
    )
    result = find_duplicate_sku_weeks(df)
    assert len(result) == 2
    assert set(result["units_sold"]) == {10, 11}


# --- find_missing_sku_weeks --------------------------------------------------


def test_find_missing_sku_weeks_finds_exactly_the_absent_combination() -> None:
    # Product A has all 3 weeks, product B is missing the middle one.
    df = _frame(
        [
            {
                "product_id": "A",
                "week_start_date": _W[0],
                "units_sold": 1,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[1],
                "units_sold": 1,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[2],
                "units_sold": 1,
                "was_stocked_out": False,
            },
            {
                "product_id": "B",
                "week_start_date": _W[0],
                "units_sold": 1,
                "was_stocked_out": False,
            },
            {
                "product_id": "B",
                "week_start_date": _W[2],
                "units_sold": 1,
                "was_stocked_out": False,
            },
        ]
    )
    missing = find_missing_sku_weeks(df)
    assert len(missing) == 1
    assert missing.iloc[0]["product_id"] == "B"
    assert missing.iloc[0]["week_start_date"] == pd.Timestamp(_W[1])


def test_find_missing_sku_weeks_empty_when_grid_is_complete() -> None:
    df = _frame(
        [
            {"product_id": "A", "week_start_date": w, "units_sold": 1, "was_stocked_out": False}
            for w in _W[:3]
        ]
    )
    assert find_missing_sku_weeks(df).empty


# --- find_zero_demand_runs ---------------------------------------------------


def test_find_zero_demand_runs_ignores_a_short_isolated_zero() -> None:
    df = _frame(
        [
            {
                "product_id": "A",
                "week_start_date": _W[0],
                "units_sold": 5,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[1],
                "units_sold": 0,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[2],
                "units_sold": 7,
                "was_stocked_out": False,
            },
        ]
    )
    assert find_zero_demand_runs(df, min_run_length=3).empty


def test_find_zero_demand_runs_flags_a_long_run_and_its_stockout_flag() -> None:
    df = _frame(
        [
            {
                "product_id": "A",
                "week_start_date": _W[0],
                "units_sold": 5,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[1],
                "units_sold": 0,
                "was_stocked_out": False,
            },
            {"product_id": "A", "week_start_date": _W[2], "units_sold": 0, "was_stocked_out": True},
            {
                "product_id": "A",
                "week_start_date": _W[3],
                "units_sold": 0,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[4],
                "units_sold": 9,
                "was_stocked_out": False,
            },
        ]
    )
    runs = find_zero_demand_runs(df, min_run_length=3)
    assert len(runs) == 1
    run = runs.iloc[0]
    assert run["product_id"] == "A"
    assert run["run_length"] == 3
    assert run["start_week"] == pd.Timestamp(_W[1])
    assert run["end_week"] == pd.Timestamp(_W[3])
    assert bool(run["any_stocked_out"])  # one of the three zero weeks was censored, not organic


# --- summarize_stockout_censoring -------------------------------------------


def test_summarize_stockout_censoring_computes_share_per_product() -> None:
    df = _frame(
        [
            {"product_id": "A", "week_start_date": _W[0], "units_sold": 5, "was_stocked_out": True},
            {
                "product_id": "A",
                "week_start_date": _W[1],
                "units_sold": 5,
                "was_stocked_out": False,
            },
            {
                "product_id": "A",
                "week_start_date": _W[2],
                "units_sold": 5,
                "was_stocked_out": False,
            },
            {"product_id": "A", "week_start_date": _W[3], "units_sold": 5, "was_stocked_out": True},
            {
                "product_id": "B",
                "week_start_date": _W[0],
                "units_sold": 5,
                "was_stocked_out": False,
            },
        ]
    )
    summary = summarize_stockout_censoring(df).set_index("product_id")
    assert summary.loc["A", "stocked_out_weeks"] == 2
    assert summary.loc["A", "weeks"] == 4
    assert summary.loc["A", "stocked_out_share"] == 0.5
    assert summary.loc["B", "stocked_out_share"] == 0.0


# --- find_outliers_iqr -------------------------------------------------------


def test_find_outliers_iqr_flags_a_clear_spike() -> None:
    # Five normal weeks around 10, one week spikes to 500.
    rows = [
        {"product_id": "A", "week_start_date": _W[i], "units_sold": v, "was_stocked_out": False}
        for i, v in enumerate([10, 11, 9, 10, 500, 10])
    ]
    df = _frame(rows)
    outliers = find_outliers_iqr(df)
    assert len(outliers) == 1
    assert outliers.iloc[0]["units_sold"] == 500


def test_find_outliers_iqr_known_limitation_on_sparse_intermittent_demand() -> None:
    """Documents, rather than hides, a real failure mode: if a SKU is zero
    often enough that Q1 == Q3 == 0, the IQR is 0 and every nonzero week is
    flagged as an outlier - even a perfectly ordinary single sale. This is
    why the EDA notebook does not apply this function blindly to every SKU
    without first checking how intermittent its demand is."""
    rows = [
        {"product_id": "A", "week_start_date": _W[i], "units_sold": v, "was_stocked_out": False}
        for i, v in enumerate([0, 0, 0, 0, 3, 0])
    ]
    df = _frame(rows)
    outliers = find_outliers_iqr(df)
    assert list(outliers["units_sold"]) == [3]
