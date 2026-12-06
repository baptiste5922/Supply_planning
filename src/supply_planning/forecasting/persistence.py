"""Persist and reload P2.3/P2.4 evaluation results (P2.5, `sql/007_forecast_evaluation.sql`).

Before this module, the backtest (`evaluate.run_backtest`) and the scenario
comparison (`scenarios.run_scenario`) only ever lived in notebook memory -
re-running the notebook was the only way to see a number. Persisting them
means a dashboard can read **saved** results (roadmap P2.5: "dashboard
metrics reconcile to saved evaluation results") instead of recomputing a
live backtest on every page load, and the dashboard and the notebook that
produced the numbers are reading the exact same rows.

The row-building functions (`_backtest_rows`, `_scenario_rows`) are kept
separate from the DB-touching `save_*` functions so the column mapping and
type conversions (notably `Timestamp` -> plain `date`, `NaN` -> `None`) are
unit-testable without a live database - the same split already used
throughout `ingestion/` and `planning/`.
"""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any

import pandas as pd
from sqlalchemy import Engine, text

from ..ingestion.db_writer import upsert_rows

BACKTEST_TABLE = "fct_forecast_backtest"
BACKTEST_PRIMARY_KEY = ("origin_week", "product_id", "week_start_date", "model")

SCENARIO_TABLE = "fct_replenishment_scenario"
SCENARIO_PRIMARY_KEY = ("planning_origin_date", "product_id", "scenario")


def _as_date(value: Any) -> date:
    return pd.Timestamp(value).date()


def _backtest_rows(results: pd.DataFrame, *, computed_at: datetime) -> list[dict[str, Any]]:
    rows = []
    for row in results.itertuples(index=False):
        forecast_units = None if math.isnan(row.forecast) else float(row.forecast)
        rows.append(
            {
                "origin_week": _as_date(row.origin_week),
                "product_id": row.product_id,
                "week_start_date": _as_date(row.week_start_date),
                "model": row.model,
                "family": row.family,
                "lead_week": int(row.lead_week),
                "was_stocked_out": bool(row.was_stocked_out),
                "actual_units": int(row.actual),
                "forecast_units": forecast_units,
                "computed_at": computed_at,
            }
        )
    return rows


def _scenario_rows(
    outcomes: pd.DataFrame, *, planning_origin_date: date, computed_at: datetime
) -> list[dict[str, Any]]:
    rows = []
    for row in outcomes.itertuples(index=False):
        rows.append(
            {
                "planning_origin_date": planning_origin_date,
                "product_id": row.product_id,
                "scenario": row.scenario,
                "family": row.family,
                "has_shortage": bool(row.has_shortage),
                "shortage_week": None if pd.isna(row.shortage_week) else int(row.shortage_week),
                "shortage_units": int(row.shortage_units),
                "proposed_quantity": int(row.proposed_quantity),
                "is_feasible": None if pd.isna(row.is_feasible) else bool(row.is_feasible),
                "missing_lead_time": bool(row.missing_lead_time),
                "computed_at": computed_at,
            }
        )
    return rows


def save_backtest_results(engine: Engine, results: pd.DataFrame, *, computed_at: datetime) -> int:
    """Upsert P2.3's `evaluate.run_backtest` output into
    `analytics.fct_forecast_backtest` - idempotent, re-running the notebook
    overwrites its own rows rather than duplicating them."""
    rows = _backtest_rows(results, computed_at=computed_at)
    return upsert_rows(
        engine,
        schema="analytics",
        table_name=BACKTEST_TABLE,
        rows=rows,
        primary_key=BACKTEST_PRIMARY_KEY,
    )


def save_scenario_outcomes(
    engine: Engine,
    outcomes: pd.DataFrame,
    *,
    planning_origin_date: date,
    computed_at: datetime,
) -> int:
    """Upsert P2.4's `scenarios.outcomes_to_frame` output into
    `analytics.fct_replenishment_scenario`."""
    rows = _scenario_rows(
        outcomes, planning_origin_date=planning_origin_date, computed_at=computed_at
    )
    return upsert_rows(
        engine,
        schema="analytics",
        table_name=SCENARIO_TABLE,
        rows=rows,
        primary_key=SCENARIO_PRIMARY_KEY,
    )


def load_backtest_results(engine: Engine) -> pd.DataFrame:
    """Read back every saved P2.3 backtest row - what the dashboard queries.

    Renames `actual_units`/`forecast_units` (the SQL schema's descriptive
    names, consistent with `demand_units`/`shortage_units` elsewhere in
    `analytics`) back to `actual`/`forecast` - the column names
    `evaluate.run_backtest`'s in-memory output already uses, and that
    `metrics.summarize_errors` is written against. Without this rename, the
    same metrics code behaves differently on live vs. saved results, which
    defeats the point of "reconciling to saved evaluation results."
    """
    with engine.connect() as conn:
        df = pd.read_sql(text(f"SELECT * FROM analytics.{BACKTEST_TABLE}"), conn)
    return df.rename(columns={"actual_units": "actual", "forecast_units": "forecast"})


def load_scenario_outcomes(engine: Engine) -> pd.DataFrame:
    """Read back every saved P2.4 scenario row - what the dashboard queries."""
    with engine.connect() as conn:
        return pd.read_sql(text(f"SELECT * FROM analytics.{SCENARIO_TABLE}"), conn)
