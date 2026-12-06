"""Chronological rolling-origin train/test splits (P2.2).

A forecast origin is the last week a model is allowed to see before it must
predict the following `horizon` weeks. Shuffling weeks at random - the
default behaviour of most train/test helpers - would let a model trained on
week 20 see week 15's actuals used to "train" week 14's prediction; that is
leakage, because at the real forecast origin week 15 is not yet observed.
`rolling_origin_splits` only ever grows the training window forward in
time and evaluates on the weeks strictly after it.

The Alpiflow sample fixture (`docs/BUSINESS_RULES.md` ASM-10) has only 30
weeks of history, not the ~3 annual cycles ASM-10 originally envisioned
(see `docs/FORECAST_EXPERIMENT.md`, "Limitations"). With `horizon=13` that
leaves little room for a backtest: this module defaults `min_train_weeks`
to 13 (symmetric with the horizon) and `step` to 1, which produces exactly
5 origins on the current fixture - the minimum this project considers
enough to see more than one backtest result, not a universally "correct"
number.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class RollingOriginSplit:
    """One backtest fold. `train_weeks` and `test_weeks` are disjoint and
    chronologically ordered: every entry in `train_weeks` is strictly
    before every entry in `test_weeks`."""

    origin_week: pd.Timestamp
    train_weeks: tuple[pd.Timestamp, ...]
    test_weeks: tuple[pd.Timestamp, ...]


def rolling_origin_splits(
    weeks: Sequence[pd.Timestamp] | pd.DatetimeIndex,
    *,
    horizon: int = 13,
    min_train_weeks: int = 13,
    step: int = 1,
) -> list[RollingOriginSplit]:
    """Build chronological rolling-origin backtest folds over `weeks`.

    `weeks` must be the sorted, de-duplicated calendar of forecast weeks
    (e.g. the unique `week_start_date` values of `fct_demand_actual`) - this
    function fails loudly on unsorted or duplicate input rather than
    silently sorting it, because a caller passing an already-wrong calendar
    is a bug to surface, not to paper over.

    Each fold's `origin_week` is the last training week; `test_weeks` are
    the `horizon` weeks immediately after it. The first fold has exactly
    `min_train_weeks` of training history; each later fold grows the
    training window by `step` weeks. Returns an empty list if `weeks` has
    fewer than `min_train_weeks + horizon` entries - too little history for
    even one fold, a legitimate state (e.g. before enough data has
    accumulated), not an error.
    """
    if horizon <= 0:
        raise ValueError(f"horizon must be positive, got {horizon}")
    if min_train_weeks <= 0:
        raise ValueError(f"min_train_weeks must be positive, got {min_train_weeks}")
    if step <= 0:
        raise ValueError(f"step must be positive, got {step}")

    weeks = tuple(pd.Timestamp(w) for w in weeks)
    if len(set(weeks)) != len(weeks):
        raise ValueError("weeks contains duplicates")
    if list(weeks) != sorted(weeks):
        raise ValueError("weeks must be sorted chronologically")

    splits: list[RollingOriginSplit] = []
    train_end = min_train_weeks - 1  # index of the last training week
    while train_end + horizon < len(weeks):
        train_weeks = weeks[: train_end + 1]
        test_weeks = weeks[train_end + 1 : train_end + 1 + horizon]
        splits.append(
            RollingOriginSplit(
                origin_week=train_weeks[-1],
                train_weeks=train_weeks,
                test_weeks=test_weeks,
            )
        )
        train_end += step

    return splits
