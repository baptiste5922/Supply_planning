"""Reporting aggregations for the P1.6 Control Tower dashboard (Streamlit).

Power BI (`docs/POWER_BI_REPORT.md`) could not be built on this platform (no
Windows, no work/school Microsoft account - §4.1) - the same blocker already
worked around in P2.5. Streamlit queries PostgreSQL directly instead of
importing a snapshot, so most KPIs can simply be read from the `analytics`
views that P1.5 already validated (`sql/006_planning_outputs.sql`):
`v_capacity_utilisation` keeps its full site/family/week grain, so it stays
filterable and is read as-is.

`v_supplier_otif` is the one exception: it pre-aggregates to one row per
supplier, which drops the ability to filter by family or product that the
dashboard's acceptance criterion ("product/time filtering works") requires.
`otif_by_supplier` below rebuilds that view's exact formula
(`docs/BUSINESS_RULES.md` §4.4, 0-day tolerance `ASM-06`) over row-level
purchase-order lines instead - the same "reconcile the formula, not a
pre-aggregated result" decision `docs/POWER_BI_REPORT.md` §1.1 made for its
DAX measures, just applied in pandas. The dashboard applies the family/
product filter as a join *before* calling this function, so the OTIF
business rule itself (what counts as due, what counts as on time) stays
testable without a database and without re-deriving it per filter.

`shortage_overview` and `weeks_of_cover_by_family` do the same for
`fct_projected_inventory` - plain groupbys, kept here (not inline in the
dashboard) so they are unit-testable against a hand-built DataFrame.
"""

from __future__ import annotations

from datetime import date

import pandas as pd


def shortage_overview(projected_inventory: pd.DataFrame) -> pd.DataFrame:
    """One row per product that has at least one projected shortage
    (`docs/BUSINESS_RULES.md` §4.2): its family, the first week the
    shortage appears, the total shortage units summed over the 13-week
    horizon, and `has_confirmed_receipt` - whether *any* confirmed receipt
    (`confirmed`/`partially_received` purchase-order lines, P1.5) lands
    anywhere in the horizon for that product, shortage week or not.

    That last column exists because a shortage with no confirmed receipt in
    the whole horizon is not a planning signal - it is the near-certain,
    structural result of this sample's demand and inventory being generated
    independently (`data/sample/README.md`), with nothing ever being added
    back to stock. A shortage on a product that *does* have a confirmed
    receipt, and still runs short, is the one actually worth a planner's
    attention (the receipt exists but is too late or too small). Only
    `weeks_ahead >= 1` rows count throughout - `weeks_ahead = 0` is the
    planning origin itself, before that week's demand is applied."""
    horizon = projected_inventory[projected_inventory["weeks_ahead"] >= 1]
    with_shortage = horizon[horizon["projected_shortage_units"] > 0]

    if with_shortage.empty:
        return pd.DataFrame(
            columns=[
                "product_id",
                "family",
                "first_shortage_week",
                "total_shortage_units",
                "has_confirmed_receipt",
            ]
        )

    first_week = (
        with_shortage.groupby("product_id")["week_start_date"]
        .min()
        .rename("first_shortage_week")
    )
    total_units = (
        with_shortage.groupby("product_id")["projected_shortage_units"]
        .sum()
        .rename("total_shortage_units")
    )
    family = with_shortage.groupby("product_id")["family"].first()
    # Reindexed to `family`'s index (products with a shortage only) - computed
    # over every horizon row for that product, not just its shortage weeks,
    # since a receipt in a non-shortage week still counts as "a supplier is
    # coming."
    has_confirmed_receipt = (
        horizon.groupby("product_id")["confirmed_receipt_units"]
        .sum()
        .gt(0)
        .reindex(family.index)
        .rename("has_confirmed_receipt")
    )

    return (
        pd.concat([family, first_week, total_units, has_confirmed_receipt], axis=1)
        .reset_index()
        .sort_values("first_shortage_week")
        .reset_index(drop=True)
    )


def weeks_of_cover_by_family(projected_inventory: pd.DataFrame) -> pd.DataFrame:
    """Average `weeks_of_cover` per family, plus a separate count of
    `no_forward_demand` SKUs (`docs/BUSINESS_RULES.md` §4.1). Both read
    only `weeks_ahead = 0` rows - the only ones where these two columns are
    not NULL (`sql/006_planning_outputs.sql`'s
    `weeks_of_cover_only_at_origin` constraint).

    The average is deliberately **not** excluding `no_forward_demand`
    SKUs (capped at 13) - this is the same choice `docs/POWER_BI_REPORT.md`
    §2.1 made for the DAX measure, and the reason the count sits next to it
    on the page rather than being silently folded away."""
    origin_rows = projected_inventory[projected_inventory["weeks_ahead"] == 0]
    return (
        origin_rows.groupby("family")
        .agg(
            avg_weeks_of_cover=("weeks_of_cover", "mean"),
            no_forward_demand_skus=("no_forward_demand", "sum"),
            sku_count=("product_id", "count"),
        )
        .reset_index()
    )


def capacity_utilisation_pct(capacity: pd.DataFrame) -> float:
    """Aggregate utilisation as a ratio of sums, not an average of
    per-row percentages (`docs/BUSINESS_RULES.md` §4.3's
    `planned_load / available_capacity x 100`, read at whatever grain the
    `capacity` rows already are). Averaging the per-row percentages instead
    would silently weight every row equally regardless of its capacity
    size - a small family's 200% week and a large family's 90% week would
    count the same, which is not what "is capacity exceeded" is asking."""
    if capacity.empty:
        return float("nan")
    return 100.0 * capacity["planned_load_units"].sum() / capacity["available_capacity_units"].sum()


def otif_by_supplier(
    lines: pd.DataFrame, suppliers: pd.DataFrame, *, as_of: date
) -> pd.DataFrame:
    """Rebuild `analytics.v_supplier_otif`'s exact formula
    (`sql/006_planning_outputs.sql`) over already dimension-filtered
    purchase-order lines, so it can be sliced by family/product the view
    itself cannot. `lines` must carry `supplier_id`, `status`,
    `promised_receipt_date`, `actual_receipt_date`. `as_of` stands in for
    the view's `CURRENT_DATE` - passed explicitly so this function has no
    hidden dependency on the wall clock and can be tested with a fixed
    date.
    """
    due = lines[
        (lines["status"] != "cancelled_by_alpiflow") & (lines["promised_receipt_date"] <= as_of)
    ].copy()
    due["is_otif"] = (due["status"] == "received") & (
        due["actual_receipt_date"] == due["promised_receipt_date"]
    )

    summary = due.groupby("supplier_id").agg(lines_due=("is_otif", "size"), otif_lines=("is_otif", "sum"))

    result = summary.reset_index().merge(suppliers, on="supplier_id", how="right")
    result[["lines_due", "otif_lines"]] = result[["lines_due", "otif_lines"]].fillna(0).astype(int)
    result["supplier_otif_pct"] = (100.0 * result["otif_lines"] / result["lines_due"]).round(1)

    return result.sort_values("supplier_otif_pct").reset_index(drop=True)[
        ["supplier_id", "supplier_name", "lines_due", "otif_lines", "supplier_otif_pct"]
    ]
