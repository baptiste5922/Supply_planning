from __future__ import annotations

import numpy as np
import pandas as pd

from supply_planning.forecasting.champion_selection import nested_champion_backtest

_FOLD_A = pd.Timestamp("2024-01-01")
_FOLD_B = pd.Timestamp("2024-01-08")
_FOLD_C = pd.Timestamp("2024-01-15")


def _row(origin_week, product_id, model, actual, forecast):
    return {
        "origin_week": origin_week,
        "product_id": product_id,
        "model": model,
        "actual": actual,
        "forecast": forecast,
    }


def test_selection_never_uses_the_held_out_fold_s_own_error():
    # "good_on_a" is perfect on fold A but bad on fold B; "good_on_b" is the
    # mirror image. If selection leaked the held-out fold's own performance
    # in, the model that is perfect *on that very fold* would always win -
    # the opposite of what this test asserts.
    results = pd.DataFrame(
        [
            _row(_FOLD_A, "SKU1", "good_on_a", actual=10, forecast=10),  # MAE 0 on A
            _row(_FOLD_B, "SKU1", "good_on_a", actual=10, forecast=20),  # MAE 10 on B
            _row(_FOLD_A, "SKU1", "good_on_b", actual=10, forecast=20),  # MAE 10 on A
            _row(_FOLD_B, "SKU1", "good_on_b", actual=10, forecast=10),  # MAE 0 on B
        ]
    )

    output = nested_champion_backtest(results, candidate_models=["good_on_a", "good_on_b"])

    held_out_a = output[output["origin_week"] == _FOLD_A]
    held_out_b = output[output["origin_week"] == _FOLD_B]
    # Held out A: selection only saw fold B, where "good_on_b" wins - even
    # though "good_on_a" was literally perfect on fold A itself.
    assert held_out_a["model"].tolist() == ["good_on_b"]
    assert held_out_a["forecast"].tolist() == [20]
    # Held out B: selection only saw fold A, where "good_on_a" wins - even
    # though "good_on_b" was literally perfect on fold B itself.
    assert held_out_b["model"].tolist() == ["good_on_a"]
    assert held_out_b["forecast"].tolist() == [20]


def test_every_fold_gets_a_turn_as_the_held_out_fold():
    results = pd.DataFrame(
        [
            _row(fold, "SKU1", model, actual=10, forecast=forecast)
            for fold in (_FOLD_A, _FOLD_B, _FOLD_C)
            for model, forecast in [("naive", 11), ("holt", 9)]
        ]
    )

    output = nested_champion_backtest(results, candidate_models=["naive", "holt"])

    assert sorted(output["origin_week"].unique()) == [_FOLD_A, _FOLD_B, _FOLD_C]
    assert len(output) == 3  # one selected row per fold for the one product


def test_selection_is_independent_per_product():
    # SKU1 and SKU2 have opposite winners - the selection for one must never
    # be influenced by the other product's rows.
    results = pd.DataFrame(
        [
            _row(_FOLD_A, "SKU1", "naive", actual=10, forecast=20),  # MAE 10
            _row(_FOLD_A, "SKU1", "holt", actual=10, forecast=10),  # MAE 0
            _row(_FOLD_B, "SKU1", "naive", actual=10, forecast=10),
            _row(_FOLD_B, "SKU1", "holt", actual=10, forecast=20),
            _row(_FOLD_A, "SKU2", "naive", actual=5, forecast=5),  # MAE 0
            _row(_FOLD_A, "SKU2", "holt", actual=5, forecast=15),  # MAE 10
            _row(_FOLD_B, "SKU2", "naive", actual=5, forecast=15),
            _row(_FOLD_B, "SKU2", "holt", actual=5, forecast=5),
        ]
    )

    output = nested_champion_backtest(results, candidate_models=["naive", "holt"])
    held_out_a = output[output["origin_week"] == _FOLD_A].set_index("product_id")["model"]

    # Held out A is selected from fold B only: SKU1's fold-B winner is
    # "naive" (MAE 0), SKU2's fold-B winner is "holt" (MAE 0).
    assert held_out_a["SKU1"] == "naive"
    assert held_out_a["SKU2"] == "holt"


def test_a_candidate_that_is_always_nan_in_the_selection_pool_is_never_picked():
    # "broken" never has a usable forecast - its MAE over any selection pool
    # is NaN, and `idxmin` must skip it rather than erroring or picking it.
    results = pd.DataFrame(
        [
            _row(_FOLD_A, "SKU1", "broken", actual=10, forecast=np.nan),
            _row(_FOLD_A, "SKU1", "naive", actual=10, forecast=12),
            _row(_FOLD_B, "SKU1", "broken", actual=10, forecast=np.nan),
            _row(_FOLD_B, "SKU1", "naive", actual=10, forecast=11),
        ]
    )

    output = nested_champion_backtest(results, candidate_models=["broken", "naive"])

    assert set(output["model"]) == {"naive"}
