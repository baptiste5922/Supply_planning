"""Tests for the P1.6 Control Tower dashboard aggregations
(`src/supply_planning/planning/reporting.py`).

These check the KPI formulas against small hand-built examples, the same
spirit as `tests/test_planning.py`'s hand-calculated recurrence - the point
is to prove the Python reimplementation never drifts from the SQL already
validated in `docs/POWER_BI_REPORT.md` §2 and `sql/006_planning_outputs.sql`.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from supply_planning.planning.reporting import (
    capacity_utilisation_pct,
    otif_by_supplier,
    shortage_overview,
    weeks_of_cover_by_family,
)


def test_shortage_overview_ignores_origin_row_and_picks_first_week() -> None:
    projected_inventory = pd.DataFrame(
        [
            # weeks_ahead = 0 (origin) must never count, even with a "shortage" value.
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 0,
                "week_start_date": date(2026, 5, 4),
                "projected_shortage_units": 999,
                "confirmed_receipt_units": 0,
            },
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 1,
                "week_start_date": date(2026, 5, 11),
                "projected_shortage_units": 0,
                "confirmed_receipt_units": 0,
            },
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 2,
                "week_start_date": date(2026, 5, 18),
                "projected_shortage_units": 10,
                "confirmed_receipt_units": 0,
            },
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 3,
                "week_start_date": date(2026, 5, 25),
                "projected_shortage_units": 5,
                "confirmed_receipt_units": 0,
            },
            # P2 never has a shortage - must not appear in the result.
            {
                "product_id": "P2",
                "family": "PACK",
                "weeks_ahead": 1,
                "week_start_date": date(2026, 5, 11),
                "projected_shortage_units": 0,
                "confirmed_receipt_units": 0,
            },
        ]
    )

    result = shortage_overview(projected_inventory)

    assert list(result["product_id"]) == ["P1"]
    row = result.iloc[0]
    assert row["family"] == "FOOT"
    assert row["first_shortage_week"] == date(2026, 5, 18)
    assert row["total_shortage_units"] == 15  # 10 + 5, week 1's zero excluded by definition
    assert row["has_confirmed_receipt"] == False  # noqa: E712


def test_shortage_overview_flags_a_confirmed_receipt_anywhere_in_the_horizon() -> None:
    projected_inventory = pd.DataFrame(
        [
            # P1: a receipt lands in week 1, a non-shortage week - still counts,
            # a supplier IS coming even though this particular week isn't late.
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 1,
                "week_start_date": date(2026, 5, 11),
                "projected_shortage_units": 0,
                "confirmed_receipt_units": 50,
            },
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 2,
                "week_start_date": date(2026, 5, 18),
                "projected_shortage_units": 8,
                "confirmed_receipt_units": 0,
            },
            # P2: no receipt anywhere in the horizon - the near-certain,
            # structural shortage case this split exists to separate out.
            {
                "product_id": "P2",
                "family": "PACK",
                "weeks_ahead": 1,
                "week_start_date": date(2026, 5, 11),
                "projected_shortage_units": 3,
                "confirmed_receipt_units": 0,
            },
        ]
    )

    result = shortage_overview(projected_inventory).set_index("product_id")

    assert result.loc["P1", "has_confirmed_receipt"] == True  # noqa: E712
    assert result.loc["P2", "has_confirmed_receipt"] == False  # noqa: E712


def test_weeks_of_cover_by_family_averages_capped_values_and_counts_them_separately() -> None:
    projected_inventory = pd.DataFrame(
        [
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 0,
                "weeks_of_cover": 2,
                "no_forward_demand": False,
            },
            # Capped-at-13, no-forward-demand SKU: pulls the average up, exactly the
            # effect docs/POWER_BI_REPORT.md §2.1 flags as needing its own count.
            {
                "product_id": "P2",
                "family": "FOOT",
                "weeks_ahead": 0,
                "weeks_of_cover": 13,
                "no_forward_demand": True,
            },
            # weeks_ahead != 0 rows for the same products must be ignored.
            {
                "product_id": "P1",
                "family": "FOOT",
                "weeks_ahead": 1,
                "weeks_of_cover": None,
                "no_forward_demand": None,
            },
        ]
    )

    result = weeks_of_cover_by_family(projected_inventory).set_index("family")

    assert result.loc["FOOT", "avg_weeks_of_cover"] == 7.5  # (2 + 13) / 2, capped value included
    assert result.loc["FOOT", "no_forward_demand_skus"] == 1
    assert result.loc["FOOT", "sku_count"] == 2


def test_capacity_utilisation_pct_is_ratio_of_sums_not_average_of_rows() -> None:
    capacity = pd.DataFrame(
        [
            # A small week at 200% and a large week at 50% average to 125%,
            # but the ratio of sums (what the business question actually asks) is lower.
            {"available_capacity_units": 10, "planned_load_units": 20},
            {"available_capacity_units": 1000, "planned_load_units": 500},
        ]
    )

    result = capacity_utilisation_pct(capacity)

    assert result == 100.0 * 520 / 1010
    assert abs(result - 51.49) < 0.01


def test_otif_by_supplier_matches_view_rules() -> None:
    as_of = date(2026, 6, 1)
    lines = pd.DataFrame(
        [
            # On time, in full -> OTIF.
            {
                "supplier_id": "S1",
                "status": "received",
                "promised_receipt_date": date(2026, 5, 1),
                "actual_receipt_date": date(2026, 5, 1),
            },
            # Late by one day -> 0-day tolerance (ASM-06) means this fails.
            {
                "supplier_id": "S1",
                "status": "received",
                "promised_receipt_date": date(2026, 5, 1),
                "actual_receipt_date": date(2026, 5, 2),
            },
            # Cancelled by Alpiflow -> excluded from the denominator entirely.
            {
                "supplier_id": "S1",
                "status": "cancelled_by_alpiflow",
                "promised_receipt_date": date(2026, 5, 1),
                "actual_receipt_date": None,
            },
            # Not yet due (promised after as_of) -> excluded, cannot be judged yet.
            {
                "supplier_id": "S1",
                "status": "confirmed",
                "promised_receipt_date": date(2026, 6, 15),
                "actual_receipt_date": None,
            },
            # Partially received counts as a failure, not as OTIF.
            {
                "supplier_id": "S2",
                "status": "partially_received",
                "promised_receipt_date": date(2026, 5, 1),
                "actual_receipt_date": date(2026, 5, 1),
            },
        ]
    )
    suppliers = pd.DataFrame(
        [
            {"supplier_id": "S1", "supplier_name": "Supplier One"},
            {"supplier_id": "S2", "supplier_name": "Supplier Two"},
            # S3 has no purchase-order lines at all -> must still appear, with n/a OTIF.
            {"supplier_id": "S3", "supplier_name": "Supplier Three"},
        ]
    )

    result = otif_by_supplier(lines, suppliers, as_of=as_of).set_index("supplier_id")

    assert result.loc["S1", "lines_due"] == 2  # the cancelled and not-yet-due lines are excluded
    assert result.loc["S1", "otif_lines"] == 1
    assert result.loc["S1", "supplier_otif_pct"] == 50.0

    assert result.loc["S2", "lines_due"] == 1
    assert result.loc["S2", "otif_lines"] == 0

    assert result.loc["S3", "lines_due"] == 0
    assert pd.isna(result.loc["S3", "supplier_otif_pct"])
