"""P1.6 — Streamlit Control Tower dashboard, replacing the blocked Power BI
report (`docs/POWER_BI_REPORT.md` §4.1 - no Windows, no work/school
Microsoft account). Same three pages, same KPI formulas, same disclosures
as the Power BI specification - just read live from PostgreSQL instead of
an imported snapshot.

Streamlit queries the database directly, so most measures are plain reads
of the `analytics` views P1.5 already validated (`sql/006_planning_outputs.sql`):
`v_capacity_utilisation` keeps its full site/family/week grain, so it stays
filterable as-is. The one exception is supplier OTIF: `v_supplier_otif`
pre-aggregates to one row per supplier and cannot be filtered by family or
product any further, so that formula is rebuilt in pandas instead
(`src/supply_planning/planning/reporting.py.otif_by_supplier`) - the same
"reconcile the formula, don't just reuse a pre-aggregated result" decision
`docs/POWER_BI_REPORT.md` §1.1 made for its DAX measures.

Run with: `streamlit run dashboard/app.py` from the repository root -
Streamlit discovers this file automatically via `dashboard/pages/`.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

SRC_PATH = Path(__file__).resolve().parent.parent.parent / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

import altair as alt
import pandas as pd
import streamlit as st
from sqlalchemy import text

from supply_planning.config import load_database_settings
from supply_planning.db import make_engine
from supply_planning.planning.reporting import (
    capacity_utilisation_pct,
    otif_by_supplier,
    shortage_overview,
    weeks_of_cover_by_family,
)

st.set_page_config(page_title="Alpiflow — Phase 1 Control Tower", layout="wide")


@st.cache_resource
def get_engine():
    return make_engine(load_database_settings())


@st.cache_data
def get_products() -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text("SELECT product_id, product_name, family FROM analytics.dim_product"), conn)


@st.cache_data
def get_suppliers() -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text("SELECT supplier_id, supplier_name FROM analytics.dim_supplier"), conn)


@st.cache_data
def get_planning_origins() -> list[date]:
    with get_engine().connect() as conn:
        rows = conn.execute(
            text("SELECT DISTINCT planning_origin_date FROM analytics.fct_projected_inventory ORDER BY 1")
        )
        return [row[0] for row in rows]


@st.cache_data
def get_projected_inventory(planning_origin_date: date) -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(
            text(
                """
                SELECT pi.*, dp.family
                FROM analytics.fct_projected_inventory pi
                JOIN analytics.dim_product dp ON dp.product_id = pi.product_id
                WHERE pi.planning_origin_date = :origin
                """
            ),
            conn,
            params={"origin": planning_origin_date},
        )


@st.cache_data
def get_capacity() -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text("SELECT * FROM analytics.v_capacity_utilisation"), conn)


@st.cache_data
def get_purchase_order_lines() -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(
            text(
                """
                SELECT pol.*, dp.family
                FROM analytics.fct_purchase_order_line pol
                JOIN analytics.dim_product dp ON dp.product_id = pol.product_id
                """
            ),
            conn,
        )


def render_limitations() -> None:
    with st.expander("Known limitations (always disclosed, never hidden)", expanded=True):
        st.markdown(
            """
- **Synthetic data**, demand and inventory generated independently of each other
  (`data/sample/README.md`) - 117 of 120 sample SKUs typically show a projected shortage. This
  is a data-generation property, not a dashboard fault.
- **Only one planning run exists** (`planning_origin_date = 2026-05-04`) - the origin selector
  below has a single option today. `docs/POWER_BI_REPORT.md` §1.3 explains why a *second* run
  would need this same selector to avoid silently double-counting a week across two runs - not
  just a cosmetic slicer.
- **Suggested purchase order quantity/date (Decision 2) is not shown here.**
  `replenishment.py` (P1.5) computes a suggested order but never persists it to any table, so no
  page can display it.
- **No currency anywhere in the data model** (Decision 3) - excess stock can only be shown in
  pieces, never in money.
- **The 95%/98% service-level target (`ASM-08`) is not wired into a numeric threshold** on the
  Weeks of Cover chart (Decision 6) - it stays a registered assumption, not a computed line. A
  separate, standalone residual-based safety-stock recommendation exists
  (`notebooks/safety_stock_recommendation.ipynb`, 2026-12-06) but is not wired into this table
  either.
- **Capacity utilisation is deliberately not capped at 100%** (`docs/BUSINESS_RULES.md` §4.3) -
  an overload must stay visible, not be smoothed away.
- **Supplier OTIF uses a 0-day tolerance** (`ASM-06`) - a one-day delay counts the same as a
  six-week delay.
            """
        )


st.title("Alpiflow — Phase 1 Supply Planning Control Tower")
st.caption(
    "Alpiflow is a fictional company. All figures are generated synthetic data - "
    "see docs/BUSINESS_RULES.md. Every number below is read live from the `analytics` "
    "schema, not a saved snapshot."
)
render_limitations()

tab_shortage, tab_capacity, tab_otif = st.tabs(
    ["Shortage & Coverage", "Capacity", "Supplier Delivery (OTIF)"]
)

with tab_shortage:
    products = get_products()
    origins = get_planning_origins()

    col_origin, col_family, col_product = st.columns(3)
    with col_origin:
        origin = st.selectbox("Planning origin", origins, key="shortage_origin")
    with col_family:
        families = st.multiselect(
            "Family",
            sorted(products["family"].unique()),
            default=sorted(products["family"].unique()),
            key="shortage_family",
        )
    filtered_products = products[products["family"].isin(families)]
    with col_product:
        selected_product = st.selectbox(
            "Product (for the chart below)",
            sorted(filtered_products["product_id"].unique()),
            key="shortage_product",
        )

    st.caption(f"Plan computed from: **{origin}**")

    projected_inventory = get_projected_inventory(origin)
    projected_inventory = projected_inventory[projected_inventory["family"].isin(families)]

    cover = weeks_of_cover_by_family(projected_inventory)
    overview = shortage_overview(projected_inventory)

    # Plain row-level average over every selected SKU, matching the DAX measure
    # (docs/POWER_BI_REPORT.md §2.1: CALCULATE(AVERAGE(...), weeks_ahead = 0)) -
    # deliberately NOT an average of `cover`'s per-family averages, which would
    # silently re-weight every family equally regardless of its SKU count.
    origin_rows = projected_inventory[projected_inventory["weeks_ahead"] == 0]

    k1, k2, k3 = st.columns(3)
    with k1:
        st.metric(
            "Weeks of Cover (avg, weeks)",
            f"{origin_rows['weeks_of_cover'].mean():.2f}" if not origin_rows.empty else "n/a",
        )
        st.caption("on-hand ÷ average weekly demand, forward-looking only, capped at 13")
    with k2:
        st.metric(
            "SKUs — no forward demand",
            int(cover["no_forward_demand_skus"].sum()) if not cover.empty else 0,
        )
        st.caption(
            "weeks_of_cover is not meaningful for these, shown separately so the average "
            "above is not read as if it included them"
        )
    with k3:
        st.metric("SKUs with shortage", overview["product_id"].nunique())
        st.caption("SKUs with a projected shortage within 13 weeks")

    # Split by whether *any* confirmed receipt lands anywhere in the horizon
    # (reporting.shortage_overview's has_confirmed_receipt). A shortage with
    # no confirmed receipt at all is the near-certain, structural result of
    # this sample's demand and inventory being generated independently
    # (data/sample/README.md) with nothing ever added back to stock - not a
    # planning signal. A shortage on a SKU that DOES have a confirmed
    # receipt and still runs short is the one worth a planner's attention.
    needs_attention = overview[overview["has_confirmed_receipt"]]
    structural = overview[~overview["has_confirmed_receipt"]]

    st.info(
        f"{len(structural)} of {len(overview)} shortage SKUs above have **no confirmed receipt "
        "anywhere in the 13-week horizon** — with nothing ever added back to stock, a shortage "
        "is the guaranteed arithmetic result, not a planning insight. This is a known property "
        "of this sample (demand and inventory are generated independently, "
        "`data/sample/README.md`), not a dashboard fault. The table below separates the "
        f"{len(needs_attention)} SKU(s) that **do** have a confirmed receipt and still run "
        "short — a real signal, since the receipt exists but is too late or too small."
    )

    st.subheader("Average weeks of cover by family")
    if not cover.empty:
        st.bar_chart(cover.set_index("family")["avg_weeks_of_cover"])
    st.caption(
        "Not compared against a numeric service-level target: ASM-08's target is a registered "
        "assumption that no part of this pipeline converts into a weeks-of-cover threshold "
        "(Decision 6, only partially answered)."
    )

    st.subheader("Needs attention — shortage despite a confirmed receipt")
    st.dataframe(
        needs_attention.drop(columns="has_confirmed_receipt"), use_container_width=True
    )

    with st.expander(
        f"Structural — no confirmed receipt in the horizon ({len(structural)} SKUs, expected)"
    ):
        st.dataframe(structural.drop(columns="has_confirmed_receipt"), use_container_width=True)

    st.subheader(f"Projected shortage over time — {selected_product}")
    product_rows = (
        projected_inventory[
            (projected_inventory["product_id"] == selected_product)
            & (projected_inventory["weeks_ahead"] >= 1)
        ]
        .sort_values("week_start_date")
    )
    if not product_rows.empty:
        st.line_chart(product_rows.set_index("week_start_date")["projected_shortage_units"])

    st.caption(
        'Decision 2 ("which purchase orders must be placed this week") is not on this page: '
        "`replenishment.py` (P1.5) computes a suggested order but never persists it to a table."
    )

with tab_capacity:
    capacity = get_capacity()
    capacity_families = sorted(capacity["family"].unique())

    col_family, col_weeks = st.columns(2)
    with col_family:
        selected_families = st.multiselect(
            "Family", capacity_families, default=capacity_families, key="capacity_family"
        )
    with col_weeks:
        week_min, week_max = capacity["week_start_date"].min(), capacity["week_start_date"].max()
        week_range = st.slider(
            "Week range",
            min_value=week_min,
            max_value=week_max,
            value=(week_min, week_max),
            key="capacity_weeks",
        )

    filtered_capacity = capacity[
        capacity["family"].isin(selected_families)
        & (capacity["week_start_date"] >= week_range[0])
        & (capacity["week_start_date"] <= week_range[1])
    ]

    st.metric(
        "Capacity utilisation (%)",
        f"{capacity_utilisation_pct(filtered_capacity):.1f}%" if not filtered_capacity.empty else "n/a",
    )
    st.caption(
        "planned load ÷ available capacity, not capped at 100% so overload is visible rather "
        "than smoothed"
    )

    st.subheader("Capacity utilisation by week and family")
    if not filtered_capacity.empty:
        chart_data = filtered_capacity.assign(
            week_start_date=pd.to_datetime(filtered_capacity["week_start_date"])
        )
        line = (
            alt.Chart(chart_data)
            .mark_line(point=True)
            .encode(
                x=alt.X("week_start_date:T", title="Week"),
                y=alt.Y("capacity_utilisation_pct:Q", title="Capacity utilisation (%)"),
                color="family:N",
            )
        )
        reference = (
            alt.Chart(pd.DataFrame({"capacity_utilisation_pct": [100]}))
            .mark_rule(strokeDash=[4, 4], color="red")
            .encode(y="capacity_utilisation_pct:Q")
        )
        st.altair_chart(line + reference, use_container_width=True)
        st.caption("Dashed red line marks 100% — above it, the plan is infeasible as scheduled.")

    st.subheader("Row-level detail")
    st.dataframe(filtered_capacity.sort_values(["family", "week_start_date"]), use_container_width=True)

with tab_otif:
    products = get_products()
    suppliers = get_suppliers()
    lines = get_purchase_order_lines()

    col_family, col_product = st.columns(2)
    with col_family:
        otif_families = st.multiselect(
            "Family",
            sorted(products["family"].unique()),
            default=sorted(products["family"].unique()),
            key="otif_family",
        )
    family_product_ids = sorted(products[products["family"].isin(otif_families)]["product_id"])
    with col_product:
        selected_products = st.multiselect(
            "Product (optional, narrows further)", family_product_ids, key="otif_product"
        )

    filtered_lines = lines[lines["family"].isin(otif_families)]
    if selected_products:
        filtered_lines = filtered_lines[filtered_lines["product_id"].isin(selected_products)]

    otif = otif_by_supplier(filtered_lines, suppliers, as_of=date.today())

    st.subheader("Supplier OTIF %, worst to best")
    st.bar_chart(otif.set_index("supplier_name")["supplier_otif_pct"])
    st.caption(
        "On-time-in-full rate (%) — lines received exactly on the promised date ÷ lines due, "
        "0-day tolerance (ASM-06)"
    )

    k1, k2 = st.columns(2)
    with k1:
        st.metric("OTIF lines", int(otif["otif_lines"].sum()))
    with k2:
        st.metric("Lines due", int(otif["lines_due"].sum()))
    st.caption(
        "Shown next to the rate so a viewer can see how many lines a percentage is based on — "
        "a 100% rate on 2 lines due reads very differently from one on 80."
    )

    st.subheader("Detail by supplier")
    st.dataframe(otif, use_container_width=True)
