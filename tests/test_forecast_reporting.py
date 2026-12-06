from __future__ import annotations

import pandas as pd
import pytest

from supply_planning.forecasting.reporting import order_quantity_error_vs_oracle, scenario_summary


def _outcomes() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "scenario": "oracle",
                "product_id": "P1",
                "has_shortage": True,
                "shortage_units": 10,
                "proposed_quantity": 50,
                "is_feasible": True,
                "missing_lead_time": False,
            },
            {
                "scenario": "oracle",
                "product_id": "P2",
                "has_shortage": False,
                "shortage_units": 0,
                "proposed_quantity": 0,
                "is_feasible": None,
                "missing_lead_time": False,
            },
            {
                "scenario": "naive",
                "product_id": "P1",
                "has_shortage": True,
                "shortage_units": 10,
                "proposed_quantity": 60,
                "is_feasible": False,
                "missing_lead_time": False,
            },
            {
                "scenario": "naive",
                "product_id": "P2",
                "has_shortage": True,
                "shortage_units": 5,
                "proposed_quantity": 40,
                "is_feasible": True,
                "missing_lead_time": False,
            },
            {
                "scenario": "croston",
                "product_id": "P1",
                "has_shortage": True,
                "shortage_units": 10,
                "proposed_quantity": 52,
                "is_feasible": True,
                "missing_lead_time": False,
            },
            {
                "scenario": "croston",
                "product_id": "P2",
                "has_shortage": False,
                "shortage_units": 0,
                "proposed_quantity": 0,
                "is_feasible": None,
                "missing_lead_time": True,
            },
        ]
    )


def test_scenario_summary_counts_shortages_orders_and_infeasibility():
    summary = scenario_summary(_outcomes())
    assert summary.loc["oracle", "skus"] == 2
    assert summary.loc["oracle", "with_shortage"] == 1
    assert summary.loc["naive", "orders_proposed"] == 2
    assert summary.loc["naive", "infeasible_orders"] == 1
    assert summary.loc["croston", "missing_lead_time"] == 1
    assert summary.loc["naive", "total_proposed_quantity"] == 100


def test_order_quantity_error_vs_oracle_matches_hand_calculation():
    # naive: |60-50| = 10 (P1), |40-0| = 40 (P2) -> mean = 25
    # croston: |52-50| = 2 (P1), |0-0| = 0 (P2) -> mean = 1
    error = order_quantity_error_vs_oracle(_outcomes())
    assert error.loc["naive", "mean_abs_order_quantity_error"] == pytest.approx(25.0)
    assert error.loc["croston", "mean_abs_order_quantity_error"] == pytest.approx(1.0)
    assert "oracle" not in error.index
