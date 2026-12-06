"""P2.5 — Streamlit reporting dashboard over the saved P2.3/P2.4 results.

Power BI is still blocked on this platform (docs/POWER_BI_REPORT.md §4.1).
This app reads exactly the two tables `sql/007_forecast_evaluation.sql`
defines and the P2.3/P2.4 notebooks write
(`src/supply_planning/forecasting/persistence.py`) - every number here is a
**saved** evaluation result, not a live recomputation, so the dashboard
reconciles to the notebooks by construction (roadmap P2.5).

Run with: `streamlit run dashboard/app.py` from the repository root.
"""

from __future__ import annotations

import sys
from pathlib import Path

SRC_PATH = Path(__file__).resolve().parent.parent / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

import pandas as pd
import streamlit as st

from supply_planning.config import load_database_settings
from supply_planning.db import make_engine
from supply_planning.forecasting.metrics import summarize_errors
from supply_planning.forecasting.persistence import load_backtest_results, load_scenario_outcomes
from supply_planning.forecasting.reporting import order_quantity_error_vs_oracle, scenario_summary

st.set_page_config(page_title="Alpiflow — Phase 2 forecasting", layout="wide")


@st.cache_resource
def get_engine():
    return make_engine(load_database_settings())


@st.cache_data
def get_backtest_results() -> pd.DataFrame:
    return load_backtest_results(get_engine())


@st.cache_data
def get_scenario_outcomes() -> pd.DataFrame:
    return load_scenario_outcomes(get_engine())


def render_limitations() -> None:
    with st.expander("Known limitations (always disclosed, never hidden)"):
        st.markdown(
            """
- **Synthetic data.** Every number on this page comes from Alpiflow's fictional,
  deterministically-generated fixture (`data/sample/`) - no real company's data.
- **208 weeks of history (~4 years) as of P2.6** - extended from the original 30 weeks by
  prepending new synthetic weeks, without ever regenerating the original ones (verified
  byte-identical). This finally makes a real annual seasonal period testable.
- **`holt_winters_52` (a real annual cycle) is now the best model** (R² 0.852) on both forecast
  accuracy (P2.3) and the resulting replenishment decision (P2.4) - a dramatic improvement
  over every model that had to do without it, including the old `seasonal_periods=4`
  illustrative stand-in (`holt_winters_4`) used before P2.6.
- **Polynomial regression (degree 2) did not diverge as predicted** on this data (largest
  forecast 50 units vs. a maximum ever observed of 68) - it still loses to the seasonal-aware
  models because it has no seasonal component, not because it blew up.
- **P2.7: a model's training input (never the evaluation target, never the oracle scenario) is
  now corrected for stockout censoring** (`ASM-12`) - the replenishment decision improved
  dramatically (mean abs. order-qty error vs. oracle: `holt_winters_52` 0.59→0.10), but the
  `was_stocked_out` segment's own error got *worse* (R² -1.34→-1.48) - an expected side effect
  of fixing a training bias, not hidden here. `PACK` family and a handful of erratic SKUs
  (~20% of products, negative R² even for the best model) are unaffected by this fix - an open
  question, not resolved by this dashboard. Full assessment and possible next trajectories:
  `docs/FORECAST_EXPERIMENT.md` §7.
- **Croston's method here is the classic, positively-biased estimator**
  (Syntetos & Boylan, 2001); the bias-corrected variant (SBA) is not implemented.
- **The replenishment scenario comparison (P2.4) used only one planning origin** - the fold
  with the most training history. This is a disclosed scope cut, not a claim the ranking
  holds at every origin.
- **114-118 of 120 proposed orders are infeasible in every scenario, including the oracle** -
  a known P1.3 limitation (demand and inventory are generated independently in this fixture),
  not something forecasting introduced.
            """
        )


st.title("Alpiflow — Phase 2 forecasting results")
st.caption(
    "Every table and chart below reads saved evaluation results from "
    "`analytics.fct_forecast_backtest` / `analytics.fct_replenishment_scenario` - "
    "the same rows the P2.3/P2.4 notebooks wrote, not a live recomputation."
)
render_limitations()

tab_models, tab_scenarios = st.tabs(["Model comparison (P2.3)", "Replenishment scenarios (P2.4)"])

with tab_models:
    backtest = get_backtest_results()

    st.subheader("Overall error by model (all folds, all products)")
    overall = summarize_errors(backtest, ["model"]).set_index("model")
    st.dataframe(overall[["n", "mae", "rmse", "r_squared"]].round(2))
    st.caption(
        "MAE/RMSE are the primary metrics; R² is supplementary (see "
        "`src/supply_planning/forecasting/metrics.py` for why MAPE is not used here)."
    )

    st.subheader("Actual vs. forecast for one product")
    col1, col2 = st.columns(2)
    with col1:
        origin_week = st.selectbox(
            "Backtest fold (origin week)", sorted(backtest["origin_week"].unique())
        )
    with col2:
        product_id = st.selectbox("Product", sorted(backtest["product_id"].unique()))

    fold_product = backtest[
        (backtest["origin_week"] == origin_week) & (backtest["product_id"] == product_id)
    ]
    if fold_product.empty:
        st.warning("No rows for this fold/product combination.")
    else:
        actual = fold_product.drop_duplicates("lead_week").set_index("lead_week")["actual"]
        chart_data = pd.DataFrame({"actual": actual})
        for model_name, rows in fold_product.groupby("model"):
            chart_data[model_name] = rows.set_index("lead_week")["forecast"]
        st.line_chart(chart_data.sort_index())

    st.subheader("Error by family")
    by_family = summarize_errors(backtest, ["model", "family"]).sort_values(["family", "model"])
    st.dataframe(by_family[["family", "model", "n", "mae", "rmse"]].round(2))

with tab_scenarios:
    outcomes = get_scenario_outcomes()

    st.subheader("Orders proposed, shortages and feasibility by scenario")
    summary = scenario_summary(outcomes).reindex(
        ["oracle", "naive", "seasonal_naive", "holt_winters_52", "croston"]
    )
    st.dataframe(summary)

    st.subheader("Order-quantity error vs. the oracle")
    st.caption(
        "The oracle scenario uses the real recorded future demand - never knowable at a real "
        "forecast origin, kept only as an upper-bound reference point, not a usable policy."
    )
    error_table = order_quantity_error_vs_oracle(outcomes)
    st.bar_chart(error_table["mean_abs_order_quantity_error"])
    st.dataframe(error_table.round(2))

    st.subheader("Error by family")
    by_family_scenario = (
        outcomes.merge(
            outcomes[outcomes["scenario"] == "oracle"][["product_id", "proposed_quantity"]].rename(
                columns={"proposed_quantity": "oracle_quantity"}
            ),
            on="product_id",
        )
        .assign(abs_error=lambda df: (df["proposed_quantity"] - df["oracle_quantity"]).abs())
        .query("scenario != 'oracle'")
        .groupby(["family", "scenario"])["abs_error"]
        .mean()
        .reset_index()
        .round(2)
    )
    st.dataframe(by_family_scenario)
