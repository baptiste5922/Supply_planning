from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd

from supply_planning.assumptions import DEFAULT_ASSUMPTIONS
from supply_planning.forecasting.scenarios import (
    average_trailing_demand,
    build_scenario_demand,
    outcomes_to_frame,
    run_scenario,
)

_ORIGIN = date(2026, 5, 25)
_WEEKS = pd.date_range("2026-03-02", periods=22, freq="W-MON")  # includes train + test + trailing
_TRAIN_WEEKS = list(_WEEKS[:13])
_TEST_WEEKS = list(_WEEKS[13:17])  # a short 4-week horizon is enough for these tests


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, index=_WEEKS)


# --- build_scenario_demand ---------------------------------------------------


def _never_stocked_out() -> pd.Series:
    return pd.Series([False] * len(_WEEKS), index=_WEEKS)


def test_build_scenario_demand_oracle_uses_actual_recorded_values():
    values = list(range(len(_WEEKS)))
    series_by_product = {"P1": _series(values)}
    demand = build_scenario_demand(
        series_by_product, _TRAIN_WEEKS, _TEST_WEEKS, forecast_fn=None, stocked_out_by_product={}
    )
    expected = {week.date(): int(values[_WEEKS.get_loc(week)]) for week in _TEST_WEEKS}
    assert demand["P1"] == expected


def test_build_scenario_demand_output_keys_are_plain_date_not_timestamp():
    # planning/replenishment compare these keys against SQL-sourced `date`
    # values, which are never equal to a `pandas.Timestamp`/`datetime` even
    # on the same calendar day - a Timestamp key here would silently look
    # like a missing week downstream instead of raising.
    series_by_product = {"P1": _series(list(range(len(_WEEKS))))}
    demand = build_scenario_demand(
        series_by_product, _TRAIN_WEEKS, _TEST_WEEKS, forecast_fn=None, stocked_out_by_product={}
    )
    assert all(type(key) is date for key in demand["P1"])


def test_build_scenario_demand_with_forecast_rounds_and_clips_negative():
    series_by_product = {"P1": _series([5.0] * len(_WEEKS))}

    def fake_forecast(train, horizon):
        return np.array([-1.4, 0.4, 2.6])

    demand = build_scenario_demand(
        series_by_product,
        _TRAIN_WEEKS,
        _TEST_WEEKS[:3],
        forecast_fn=fake_forecast,
        stocked_out_by_product={"P1": _never_stocked_out()},
    )
    assert list(demand["P1"].values()) == [0, 0, 3]


def test_build_scenario_demand_corrects_censored_training_weeks_before_fitting():
    # P2.7: a censored training week must reach forecast_fn already
    # corrected - never the oracle branch, only a real forecasting model.
    # Uses its own 3-year weekly index (unlike the module-level _WEEKS,
    # which spans too few consecutive weeks to ever repeat an ISO week) so
    # the censored week has a real same-ISO-week comparator to be corrected
    # from: 2021-01-04, 2022-01-03 and 2023-01-02 are all ISO week 1.
    train_weeks = [pd.Timestamp(d) for d in ["2021-01-04", "2022-01-03", "2023-01-02"]]
    test_weeks = [pd.Timestamp("2023-01-09")]
    series = pd.Series([1.0, 5.0, 5.0, 0.0], index=train_weeks + test_weeks)
    was_stocked_out = pd.Series([True, False, False, False], index=train_weeks + test_weeks)
    series_by_product = {"P1": series}

    seen_train = {}

    def capturing_forecast(train, horizon):
        seen_train["train"] = train
        return np.array([0.0] * horizon)

    build_scenario_demand(
        series_by_product,
        train_weeks,
        test_weeks,
        forecast_fn=capturing_forecast,
        stocked_out_by_product={"P1": was_stocked_out},
    )
    # the censored 2021-01-04 week (recorded as 1.0) is replaced by the
    # median of the other, non-censored ISO-week-1 training weeks (5.0,
    # 5.0) before the fake model ever sees it.
    assert seen_train["train"].loc[train_weeks[0]] == 5.0


# --- average_trailing_demand --------------------------------------------------


def test_average_trailing_demand_uses_only_the_window_before_origin():
    # 8-week trailing window before 2026-05-25 is 2026-03-30..2026-05-18.
    values = [10.0] * len(_WEEKS)
    series = _series(values)
    trailing_start = pd.Timestamp(_ORIGIN) - pd.Timedelta(56, unit="D")
    series.loc[(series.index >= trailing_start) & (series.index < pd.Timestamp(_ORIGIN))] = 20.0
    result = average_trailing_demand({"P1": series}, _ORIGIN)
    assert result["P1"] == 20.0


# --- run_scenario --------------------------------------------------------------

_HORIZON = [_ORIGIN + timedelta(weeks=i) for i in range(1, 14)]
_HAND_DEMAND = {_HORIZON[0]: 40, _HORIZON[1]: 50, _HORIZON[2]: 45}
for _extra in _HORIZON[3:]:
    _HAND_DEMAND[_extra] = 0
_HAND_RECEIPTS = {_HORIZON[1]: 20}


def test_run_scenario_matches_the_p1_5_hand_calculated_example():
    # Same arithmetic as tests/test_planning.py: OH=100, SS=30 -> shortage of
    # 45 units at week 3, NUTRI's 3-week lead time arrives exactly in time.
    # safety_stock_units = round(safety_stock_weeks["NUTRI"] * avg_demand) =
    # round(2 * 15.0) = 30, matching the hand example's SS_s=30.
    products = [{"product_id": "NUTRI-001", "family": "NUTRI"}]
    outcomes = run_scenario(
        scenario_name="hand_example",
        products=products,
        weekly_demand_by_product={"NUTRI-001": _HAND_DEMAND},
        on_hand_by_product={"NUTRI-001": 100},
        average_demand_by_product={"NUTRI-001": 15.0},
        receipts_by_product={"NUTRI-001": _HAND_RECEIPTS},
        horizon_weeks=_HORIZON,
        planning_origin_date=_ORIGIN,
        assumptions=DEFAULT_ASSUMPTIONS,
    )
    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.has_shortage is True
    assert outcome.shortage_week == 3
    assert outcome.shortage_units == 45
    assert outcome.proposed_quantity == max(45, DEFAULT_ASSUMPTIONS.moq_units["NUTRI"])
    assert outcome.is_feasible is True
    assert outcome.missing_lead_time is False


def test_run_scenario_skips_products_without_an_on_hand_snapshot():
    products = [{"product_id": "NO-SNAPSHOT", "family": "NUTRI"}]
    outcomes = run_scenario(
        scenario_name="s",
        products=products,
        weekly_demand_by_product={},
        on_hand_by_product={},  # no snapshot for NO-SNAPSHOT
        average_demand_by_product={},
        receipts_by_product={},
        horizon_weeks=_HORIZON,
        planning_origin_date=_ORIGIN,
        assumptions=DEFAULT_ASSUMPTIONS,
    )
    assert outcomes == []


def test_run_scenario_flags_missing_lead_time_instead_of_raising():
    # A duck-typed stand-in for Assumptions with an incomplete lead_time_weeks
    # (same trick as test_planning.py's incomplete_lead_times) - NUTRI is a
    # valid, known family so safety-stock sizing still works; only the
    # lead-time lookup is deliberately incomplete, to isolate run_scenario's
    # try/except around propose_purchase_order from the rest of the pipeline.
    incomplete_assumptions = SimpleNamespace(
        safety_stock_weeks=DEFAULT_ASSUMPTIONS.safety_stock_weeks,
        lead_time_weeks={
            k: v for k, v in DEFAULT_ASSUMPTIONS.lead_time_weeks.items() if k != "NUTRI"
        },
        moq_units=DEFAULT_ASSUMPTIONS.moq_units,
    )
    products = [{"product_id": "NUTRI-001", "family": "NUTRI"}]
    outcomes = run_scenario(
        scenario_name="s",
        products=products,
        weekly_demand_by_product={"NUTRI-001": _HAND_DEMAND},
        on_hand_by_product={"NUTRI-001": 100},
        average_demand_by_product={"NUTRI-001": 15.0},
        receipts_by_product={"NUTRI-001": {}},
        horizon_weeks=_HORIZON,
        planning_origin_date=_ORIGIN,
        assumptions=incomplete_assumptions,
    )
    assert len(outcomes) == 1
    assert outcomes[0].missing_lead_time is True
    assert outcomes[0].proposed_quantity == 0


# --- outcomes_to_frame ---------------------------------------------------------


def test_outcomes_to_frame_has_one_row_per_outcome():
    products = [{"product_id": "NUTRI-001", "family": "NUTRI"}]
    outcomes = run_scenario(
        scenario_name="oracle",
        products=products,
        weekly_demand_by_product={"NUTRI-001": _HAND_DEMAND},
        on_hand_by_product={"NUTRI-001": 100},
        average_demand_by_product={"NUTRI-001": 15.0},
        receipts_by_product={"NUTRI-001": _HAND_RECEIPTS},
        horizon_weeks=_HORIZON,
        planning_origin_date=_ORIGIN,
        assumptions=DEFAULT_ASSUMPTIONS,
    )
    frame = outcomes_to_frame(outcomes)
    assert len(frame) == 1
    assert frame.loc[0, "scenario"] == "oracle"
    assert frame.loc[0, "shortage_units"] == 45
