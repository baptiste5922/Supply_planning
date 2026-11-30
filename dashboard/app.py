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
- **30 weeks of history, not the ~3 years `docs/BUSINESS_RULES.md` originally envisioned**
  (`docs/FORECAST_EXPERIMENT.md` §3) - no annual seasonality can be estimated or validated
  from this fixture.
- **Holt-Winters' `seasonal_periods=4` is an illustrative assumption, not a validated
  Alpiflow business cycle** - chosen only because it is the largest period that still fits
  inside the smallest backtest training window.
- **Croston's method here is the classic, positively-biased estimator**
  (Syntetos & Boylan, 2001); the bias-corrected variant (SBA) is not implemented.
- **The replenishment scenario comparison (P2.4) used only one planning origin** - the P2.2
  fold with the most training history. This is a disclosed scope cut, not a claim the
  ranking holds at every origin.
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
        origin_week = st.selectbox("Backtest fold (origin week)", sorted(backtest["origin_week"].unique()))
    with col2:
        product_id = st.selectbox("Product", sorted(backtest["product_id"].unique()))

    fold_product = backtest[(backtest["origin_week"] == origin_week) & (backtest["product_id"] == product_id)]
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
    summary = scenario_summary(outcomes).reindex(["oracle", "naive", "holt", "croston"])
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
