"""Shared aggregations over the P2.4 scenario-outcome table (P2.5).

Both `notebooks/p2_4_replenishment_scenarios.ipynb` and the Streamlit
dashboard (`dashboard/app.py`) call these same two functions, rather than
each recomputing the same groupby independently - the two would otherwise be
free to silently drift apart, which defeats the point of a dashboard that is
supposed to "reconcile to saved evaluation results" (roadmap P2.5).
"""

from __future__ import annotations

import pandas as pd


def scenario_summary(outcomes: pd.DataFrame) -> pd.DataFrame:
    """One row per scenario: SKU count, how many had a shortage, how many
    got a proposed order, how many of those were infeasible, how many were
    excluded for a missing lead time, and the total proposed quantity."""
    return outcomes.groupby("scenario").agg(
        skus=("product_id", "count"),
        with_shortage=("has_shortage", "sum"),
        orders_proposed=("proposed_quantity", lambda s: (s > 0).sum()),
        infeasible_orders=("is_feasible", lambda s: (s == False).sum()),  # noqa: E712
        missing_lead_time=("missing_lead_time", "sum"),
        total_proposed_quantity=("proposed_quantity", "sum"),
    )


def order_quantity_error_vs_oracle(
    outcomes: pd.DataFrame, *, oracle_scenario: str = "oracle"
) -> pd.DataFrame:
    """Mean absolute `proposed_quantity` error of every non-oracle scenario
    against `oracle_scenario`, per product then averaged - the number that
    actually matters for a purchasing decision, not demand-forecast error
    alone (`docs/FORECAST_EXPERIMENT.md` and the P2.4 session log entry)."""
    oracle_quantity = outcomes[outcomes["scenario"] == oracle_scenario].set_index("product_id")[
        "proposed_quantity"
    ]

    rows = []
    for scenario_name in sorted(outcomes["scenario"].unique()):
        if scenario_name == oracle_scenario:
            continue
        scenario_quantity = outcomes[outcomes["scenario"] == scenario_name].set_index("product_id")[
            "proposed_quantity"
        ]
        error = (scenario_quantity - oracle_quantity).abs()
        rows.append({"scenario": scenario_name, "mean_abs_order_quantity_error": error.mean()})

    return pd.DataFrame(rows).set_index("scenario")
