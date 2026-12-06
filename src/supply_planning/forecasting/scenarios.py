"""Replenishment scenario comparison (P2.4).

`planning/run.py`'s own docstring discloses the P1.5 stand-in: "until Phase
2 produces a real forecast, every week of the 13-week horizon ... is read
from `analytics.fct_demand_actual`." P2.3 now has real forecasts. This
module replaces that stand-in and asks the actual Phase 2 business
question (`docs/PROJECT_BRIEF.md`): does a forecast change a replenishment
decision, and by how much?

**Forecasting and replenishment stay separate components, unchanged from
P1.5**: every scenario below calls the exact same, untouched
`planning.projected_inventory.compute_projected_inventory` and
`planning.replenishment.propose_purchase_order` - only the `weekly_demand`
mapping fed into them differs per scenario. Nothing here alters P1.5's
logic or its persisted `analytics.fct_projected_inventory` table.

The two small queries below (`load_on_hand`, `load_confirmed_receipts`)
intentionally mirror `planning/run.py`'s own queries rather than refactoring
it into a shared helper - P1.5's pipeline is already working and validated
(`docs/POWER_BI_REPORT.md`'s SQL reconciliation), and this comparison does
not need to risk it for a few lines of duplicated SQL.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import pandas as pd
from sqlalchemy import Engine, text

from ..assumptions import Assumptions
from ..planning.projected_inventory import ProjectedInventoryWeek, compute_projected_inventory
from ..planning.replenishment import MissingLeadTimeError, propose_purchase_order
from .censoring import reconstruct_censored_weeks
from .evaluate import ForecastFn

AVERAGE_DEMAND_WINDOW_WEEKS = 8  # mirrors planning/run.py's safety-stock sizing window


def load_on_hand(engine: Engine, planning_origin_date: date) -> dict[str, int]:
    """Available on-hand (`on_hand_qty - allocated_qty`) per product at or
    before `planning_origin_date` - same query as `planning/run.py`."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT DISTINCT ON (product_id) product_id, on_hand_qty, allocated_qty
                FROM analytics.fct_inventory_snapshot
                WHERE snapshot_date <= :origin
                ORDER BY product_id, snapshot_date DESC
                """
            ),
            {"origin": planning_origin_date},
        ).mappings()
        return {row["product_id"]: row["on_hand_qty"] - row["allocated_qty"] for row in rows}


def load_confirmed_receipts(
    engine: Engine, horizon_weeks: Sequence[date]
) -> dict[str, dict[date, int]]:
    """Confirmed/partially-received purchase-order quantities per product,
    per week of `horizon_weeks` - same query as `planning/run.py`."""
    receipts: dict[str, dict[date, int]] = {}
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT pol.product_id, cal.week_start_date, SUM(pol.ordered_qty) AS receipt_units
                FROM analytics.fct_purchase_order_line pol
                JOIN analytics.dim_calendar cal ON cal.calendar_date = pol.promised_receipt_date
                WHERE pol.status IN ('confirmed', 'partially_received')
                  AND cal.week_start_date = ANY(:weeks)
                GROUP BY pol.product_id, cal.week_start_date
                """
            ),
            {"weeks": list(horizon_weeks)},
        ).mappings()
        for row in rows:
            receipts.setdefault(row["product_id"], {})[row["week_start_date"]] = int(
                row["receipt_units"]
            )
    return receipts


def average_trailing_demand(
    series_by_product: Mapping[str, pd.Series], planning_origin_date: date
) -> dict[str, float]:
    """Mean `units_sold` over the `AVERAGE_DEMAND_WINDOW_WEEKS` weeks
    immediately before the origin, per product - used to size
    `safety_stock_units` exactly as `planning/run.py` does (ASM-03), from
    data already loaded in memory rather than a third SQL query."""
    # `unit="D"` explicitly: pandas' keyword form (`pd.Timedelta(days=...)`)
    # goes through NumPy's deprecated unit-less timedelta path.
    trailing_start = pd.Timestamp(planning_origin_date) - pd.Timedelta(
        AVERAGE_DEMAND_WINDOW_WEEKS * 7, unit="D"
    )
    origin_ts = pd.Timestamp(planning_origin_date)
    return {
        product_id: series.loc[(series.index >= trailing_start) & (series.index < origin_ts)].mean()
        for product_id, series in series_by_product.items()
    }


def build_scenario_demand(
    series_by_product: Mapping[str, pd.Series],
    train_weeks: Sequence[date],
    test_weeks: Sequence[date],
    forecast_fn: ForecastFn | None,
    stocked_out_by_product: Mapping[str, pd.Series],
) -> dict[str, dict[date, int]]:
    """Build the `weekly_demand` mapping every scenario feeds into the
    unchanged P1.5 planning functions.

    `forecast_fn=None` is the **oracle scenario**: the real recorded
    `units_sold` for `test_weeks` - what P1.5 assumed for every week before
    any forecast existed. It is never knowable at a real forecast origin;
    it exists here only as an upper-bound comparison point, not a usable
    policy - so, unlike every other scenario, its demand is never passed
    through `censoring.reconstruct_censored_weeks` (P2.7): oracle must stay
    the real recorded future, not a corrected version of it. Otherwise
    `forecast_fn` is fit on `train_weeks`, corrected for stockout censoring
    first, and its flat horizon forecast is rounded to the nearest
    non-negative integer unit for every test week (`units_sold` is a
    whole-piece count, never fractional or negative).

    Output keys are always plain `datetime.date`, regardless of whether
    `test_weeks`/`series.index` are `date` or `pandas.Timestamp` - this
    dict is consumed by `planning.projected_inventory`/`planning.replenishment`
    (typed `Mapping[date, int]`) and compared against purchase-order receipt
    weeks that come back from SQL as plain `date`; a `Timestamp` key would
    silently fail to match either and look like a missing week instead of an
    error (`datetime` and `date` objects compare unequal even on the same
    calendar day).
    """
    test_dates = [pd.Timestamp(week).date() for week in test_weeks]
    demand_by_product: dict[str, dict[date, int]] = {}
    for product_id, series in series_by_product.items():
        if forecast_fn is None:
            demand_by_product[product_id] = {
                week_date: int(series.loc[week])
                for week, week_date in zip(test_weeks, test_dates, strict=True)
            }
        else:
            train = series.loc[list(train_weeks)]
            train = reconstruct_censored_weeks(
                train, stocked_out_by_product[product_id].loc[list(train_weeks)]
            )
            forecast = forecast_fn(train, len(test_dates))
            demand_by_product[product_id] = {
                week_date: max(0, round(value))
                # strict=True: the forecast was requested at exactly len(test_dates).
                for week_date, value in zip(test_dates, forecast, strict=True)
            }
    return demand_by_product


@dataclass(frozen=True)
class ScenarioOutcome:
    scenario: str
    product_id: str
    family: str
    pi_rows: list[ProjectedInventoryWeek]
    has_shortage: bool
    shortage_week: int | None
    shortage_units: int
    proposed_quantity: int
    is_feasible: bool | None  # None when no order was proposed (no shortage)
    missing_lead_time: bool


def run_scenario(
    *,
    scenario_name: str,
    products: Sequence[Mapping[str, str]],
    weekly_demand_by_product: Mapping[str, Mapping[date, int]],
    on_hand_by_product: Mapping[str, int],
    average_demand_by_product: Mapping[str, float],
    receipts_by_product: Mapping[str, Mapping[date, int]],
    horizon_weeks: Sequence[date],
    planning_origin_date: date,
    assumptions: Assumptions,
) -> list[ScenarioOutcome]:
    """Run one scenario's demand through the unchanged P1.5 planning
    functions for every product that has an on-hand snapshot. Products
    without one are silently skipped here (same `missing_inventory_snapshot`
    case `planning/run.py` reports) - this comparison is about the demand
    input, not re-litigating P1.5's own data-quality reporting.
    """
    outcomes: list[ScenarioOutcome] = []
    for product in products:
        product_id, family = product["product_id"], product["family"]
        if product_id not in on_hand_by_product:
            continue

        weekly_demand = weekly_demand_by_product[product_id]
        safety_stock_units = round(
            assumptions.safety_stock_weeks[family] * average_demand_by_product.get(product_id, 0.0)
        )
        pi_rows = compute_projected_inventory(
            on_hand_available=on_hand_by_product[product_id],
            safety_stock_units=safety_stock_units,
            horizon_weeks=list(horizon_weeks),
            weekly_demand=weekly_demand,
            weekly_confirmed_receipts=receipts_by_product.get(product_id, {}),
        )

        missing_lead_time = False
        proposed_quantity = 0
        is_feasible: bool | None = None
        has_shortage = any(
            row.projected_shortage_units > 0 for row in pi_rows if row.weeks_ahead > 0
        )
        shortage_week = next(
            (
                row.weeks_ahead
                for row in pi_rows
                if row.weeks_ahead > 0 and row.projected_shortage_units > 0
            ),
            None,
        )
        shortage_units = next(
            (row.projected_shortage_units for row in pi_rows if row.weeks_ahead == shortage_week),
            0,
        )

        try:
            suggestion = propose_purchase_order(
                product_id=product_id,
                family=family,
                order_reference_date=planning_origin_date,
                projected_inventory_weeks=pi_rows,
                lead_time_weeks=assumptions.lead_time_weeks,
                moq_units=assumptions.moq_units,
            )
        except MissingLeadTimeError:
            missing_lead_time = True
        else:
            if suggestion is not None:
                proposed_quantity = suggestion.suggested_quantity
                is_feasible = suggestion.is_feasible

        outcomes.append(
            ScenarioOutcome(
                scenario=scenario_name,
                product_id=product_id,
                family=family,
                pi_rows=pi_rows,
                has_shortage=has_shortage,
                shortage_week=shortage_week,
                shortage_units=shortage_units,
                proposed_quantity=proposed_quantity,
                is_feasible=is_feasible,
                missing_lead_time=missing_lead_time,
            )
        )
    return outcomes


def outcomes_to_frame(outcomes: Sequence[ScenarioOutcome]) -> pd.DataFrame:
    """Flatten `ScenarioOutcome` (minus `pi_rows`, kept only for an
    individual SKU's inventory-trajectory plot) into one comparison table."""
    return pd.DataFrame(
        [
            {
                "scenario": o.scenario,
                "product_id": o.product_id,
                "family": o.family,
                "has_shortage": o.has_shortage,
                "shortage_week": o.shortage_week,
                "shortage_units": o.shortage_units,
                "proposed_quantity": o.proposed_quantity,
                "is_feasible": o.is_feasible,
                "missing_lead_time": o.missing_lead_time,
            }
            for o in outcomes
        ]
    )
