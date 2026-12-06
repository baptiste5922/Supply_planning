from __future__ import annotations

import math

import pytest

from supply_planning.planning.safety_stock import recommend_safety_stock


def test_recommended_units_matches_the_formula_by_hand():
    result = recommend_safety_stock(
        residual_std_by_product={"SKU1": 2.0},
        average_demand_by_product={"SKU1": 10.0},
        family_by_product={"SKU1": "PACK"},
        lead_time_weeks={"PACK": 6},
        current_safety_stock_weeks={"PACK": 2},
        z=1.65,
    )
    row = result.iloc[0]
    expected_units = 1.65 * 2.0 * math.sqrt(6)
    assert row["recommended_safety_stock_units"] == round(expected_units)
    assert row["recommended_safety_stock_weeks"] == pytest.approx(expected_units / 10.0)


def test_current_value_is_read_from_the_family_not_recomputed():
    result = recommend_safety_stock(
        residual_std_by_product={"SKU1": 2.0},
        average_demand_by_product={"SKU1": 10.0},
        family_by_product={"SKU1": "FOOT"},
        lead_time_weeks={"FOOT": 10},
        current_safety_stock_weeks={"FOOT": 3},
    )
    row = result.iloc[0]
    assert row["current_safety_stock_weeks"] == 3
    assert row["current_safety_stock_units"] == 30  # 3 weeks x 10 units/week


def test_zero_average_demand_gives_nan_weeks_not_a_division_error():
    result = recommend_safety_stock(
        residual_std_by_product={"SKU1": 2.0},
        average_demand_by_product={"SKU1": 0.0},
        family_by_product={"SKU1": "PACK"},
        lead_time_weeks={"PACK": 6},
        current_safety_stock_weeks={"PACK": 2},
    )
    assert math.isnan(result.iloc[0]["recommended_safety_stock_weeks"])
    assert result.iloc[0]["recommended_safety_stock_units"] > 0  # units are still computable


def test_nan_residual_std_gives_a_nan_row_not_a_crash():
    result = recommend_safety_stock(
        residual_std_by_product={"SKU1": float("nan")},
        average_demand_by_product={"SKU1": 10.0},
        family_by_product={"SKU1": "PACK"},
        lead_time_weeks={"PACK": 6},
        current_safety_stock_weeks={"PACK": 2},
    )
    assert math.isnan(result.iloc[0]["recommended_safety_stock_units"])
    assert math.isnan(result.iloc[0]["recommended_safety_stock_weeks"])
    # current_safety_stock_units is unaffected - it never depends on residual_std.
    assert result.iloc[0]["current_safety_stock_units"] == 20


def test_each_product_uses_its_own_family_s_lead_time_and_current_value():
    result = recommend_safety_stock(
        residual_std_by_product={"SKU-FOOT": 1.0, "SKU-PACK": 1.0},
        average_demand_by_product={"SKU-FOOT": 5.0, "SKU-PACK": 5.0},
        family_by_product={"SKU-FOOT": "FOOT", "SKU-PACK": "PACK"},
        lead_time_weeks={"FOOT": 10, "PACK": 6},
        current_safety_stock_weeks={"FOOT": 3, "PACK": 2},
    ).set_index("product_id")

    assert result.loc["SKU-FOOT", "lead_time_weeks"] == 10
    assert result.loc["SKU-PACK", "lead_time_weeks"] == 6
    assert result.loc["SKU-FOOT", "current_safety_stock_weeks"] == 3
    assert result.loc["SKU-PACK", "current_safety_stock_weeks"] == 2
    # Same residual_std and demand, different lead time -> different recommendation.
    assert (
        result.loc["SKU-FOOT", "recommended_safety_stock_units"]
        > result.loc["SKU-PACK", "recommended_safety_stock_units"]
    )
