"""Reusable demand EDA functions (P2.1).

Each function takes the weekly demand frame returned by `load_weekly_demand`
- one row per `product_id` x `week_start_date`, the grain already decided in
P1.1 for `analytics.fct_demand_actual` (docs/DATA_DICTIONARY.md §4). No
aggregation or new grain is introduced here; this module only asks questions
of the existing fact, per P2.1's acceptance criteria (duplicates, missing
periods, zero sales, outliers) plus the two already-decided data limitations
it must disclose rather than silently correct:

- stockout censoring: `was_stocked_out` (P1.3) marks a week whose recorded
  `units_sold` may understate true demand. This module never adjusts the
  number upward - it only surfaces the flag so a later forecasting step
  can decide what to do with a censored week.
- collection end-of-life: decided in P2.1 (docs/BUSINESS_RULES.md §6) **not**
  to be modelled in v1 - the P1.3 generator gives every SKU a full history,
  so there is no real end-of-life case in this data to detect.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sqlalchemy import Engine, text

_DEMAND_QUERY = """
    SELECT
        d.product_id,
        p.family,
        d.week_start_date,
        d.units_sold,
        d.was_stocked_out
    FROM analytics.fct_demand_actual AS d
    JOIN analytics.dim_product AS p ON p.product_id = d.product_id
    ORDER BY d.product_id, d.week_start_date
"""


def load_weekly_demand(engine: Engine) -> pd.DataFrame:
    """Load the weekly demand fact at its existing grain, joined to
    `dim_product` only for the `family` breakdown the EDA needs - no
    aggregation, no new grain."""
    with engine.connect() as conn:
        df = pd.read_sql(text(_DEMAND_QUERY), conn)
    df["week_start_date"] = pd.to_datetime(df["week_start_date"])
    return df


def find_duplicate_sku_weeks(df: pd.DataFrame) -> pd.DataFrame:
    """Rows sharing the same (`product_id`, `week_start_date`) key.

    The `clean`/`analytics` primary key (sql/003_clean_tables.sql,
    sql/004_analytics_tables.sql) should make this always empty - this
    function exists so the EDA *shows* that check was actually run against
    the real data, rather than only trusting the schema never to have been
    bypassed (e.g. by a direct `INSERT` outside the ingestion path).
    """
    is_duplicate = df.duplicated(subset=["product_id", "week_start_date"], keep=False)
    return df.loc[is_duplicate].sort_values(["product_id", "week_start_date"])


def find_missing_sku_weeks(df: pd.DataFrame) -> pd.DataFrame:
    """Product x week combinations with no row at all.

    Computed against the full grid of every product and every week that
    appear anywhere in `df` - the same logic `ingestion/demand_actual.py`
    already applies at load time (`missing_sku_week`), recomputed here
    because that check's result is a transient `QualityReport`, never
    persisted to a queryable table (see the P1.4 session log).
    """
    all_products = df["product_id"].unique()
    all_weeks = df["week_start_date"].unique()
    full_grid = pd.MultiIndex.from_product(
        [all_products, all_weeks], names=["product_id", "week_start_date"]
    )
    present = pd.MultiIndex.from_frame(df[["product_id", "week_start_date"]])
    missing_index = full_grid.difference(present)
    return missing_index.to_frame(index=False)


def find_zero_demand_runs(df: pd.DataFrame, *, min_run_length: int = 3) -> pd.DataFrame:
    """Consecutive runs of `units_sold == 0` of at least `min_run_length`
    weeks, per product.

    A short isolated zero week is expected for intermittent demand
    (docs/BUSINESS_RULES.md's family assumptions); a long run is either a
    genuine slow mover or - check `any_stocked_out` before trusting it - a
    supply problem masquerading as no demand.
    """
    results: list[dict[str, object]] = []
    for product_id, product_rows in df.sort_values("week_start_date").groupby("product_id"):
        is_zero = product_rows["units_sold"] == 0
        run_id = (is_zero != is_zero.shift()).cumsum()
        for _, run in product_rows.groupby(run_id):
            if run["units_sold"].eq(0).all() and len(run) >= min_run_length:
                results.append(
                    {
                        "product_id": product_id,
                        "start_week": run["week_start_date"].min(),
                        "end_week": run["week_start_date"].max(),
                        "run_length": len(run),
                        "any_stocked_out": bool(run["was_stocked_out"].any()),
                    }
                )
    return pd.DataFrame(
        results,
        columns=["product_id", "start_week", "end_week", "run_length", "any_stocked_out"],
    )


def summarize_stockout_censoring(df: pd.DataFrame) -> pd.DataFrame:
    """Per-product count and share of weeks flagged `was_stocked_out`.

    A disclosure, not a correction: `units_sold` is never adjusted upward
    for a censored week (docs/BUSINESS_RULES.md §6). A forecasting model
    built later must be told which weeks to treat with caution through
    this flag, not have the number silently inflated here.
    """
    summary = (
        df.groupby("product_id")
        .agg(weeks=("units_sold", "size"), stocked_out_weeks=("was_stocked_out", "sum"))
        .reset_index()
    )
    summary["stocked_out_share"] = summary["stocked_out_weeks"] / summary["weeks"]
    return summary.sort_values("stocked_out_share", ascending=False)


@dataclass(frozen=True)
class OutlierBounds:
    lower: float
    upper: float


def find_outliers_iqr(df: pd.DataFrame, *, multiplier: float = 1.5) -> pd.DataFrame:
    """Per-product IQR outlier detection on `units_sold` (Tukey's rule).

    Chosen over a z-score because `units_sold` is non-negative and, for
    most SKUs, heavily right-skewed with many zeros - a z-score assumes a
    roughly symmetric distribution, which intermittent SKU-week demand is
    not. This has a known failure mode worth disclosing rather than
    hiding: for a SKU sparse enough that Q1 == Q3 == 0, the IQR is 0 and
    every nonzero week gets flagged. That is a true statement about how
    unstable Tukey's rule is on sparse counts, not a bug to patch around
    here - the EDA notebook surfaces it as a finding.
    """
    flagged_frames: list[pd.DataFrame] = []
    for _, product_rows in df.groupby("product_id"):
        q1, q3 = product_rows["units_sold"].quantile([0.25, 0.75])
        iqr = q3 - q1
        bounds = OutlierBounds(lower=q1 - multiplier * iqr, upper=q3 + multiplier * iqr)
        out_of_bounds = product_rows[
            (product_rows["units_sold"] < bounds.lower)
            | (product_rows["units_sold"] > bounds.upper)
        ].copy()
        out_of_bounds["lower_bound"] = bounds.lower
        out_of_bounds["upper_bound"] = bounds.upper
        flagged_frames.append(out_of_bounds)

    if not flagged_frames:
        return df.iloc[0:0]
    return pd.concat(flagged_frames).sort_values(["product_id", "week_start_date"])
