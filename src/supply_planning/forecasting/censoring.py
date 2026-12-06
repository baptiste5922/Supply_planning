"""Correct stockout-censored demand before it reaches a model fit (P2.7).

`was_stocked_out` (P1.3) marks a week whose recorded `units_sold` may
understate true demand - the sale was capped by what was physically on the
shelf, not by what customers wanted. P2.1/P2.2/P2.3 deliberately never
corrected this: it was surfaced as a flag and used only to *segment* error
after the fact (`docs/FORECAST_EXPERIMENT.md` §4), never to change what a
model is fit on. That left every model's training input systematically
biased low on censored weeks - confirmed on the P2.6-extended backtest, the
`was_stocked_out` segment has a strongly negative R² (worse than predicting
the mean), the single clearest driver of the "errors are still huge"
observation that triggered this task.

The fix implemented here only ever touches a model's **training input**,
never the recorded actual used to grade a forecast (`evaluate.run_backtest`
still scores against what was really sold - there is no way to know what
*would* have sold, and inventing one would be exactly the kind of silent
business-rule invention `CLAUDE.md` rules out) and never the **oracle**
scenario in `scenarios.build_scenario_demand` (oracle's whole point is to be
the real recorded future demand, not a corrected version of it).

**Method (confirmed with the user before implementing):** a censored week is
replaced by the median of the *other, non-censored* weeks sharing the same
ISO week number, drawn only from the series passed in. Annual seasonality
is exactly why a same-ISO-week comparator is a reasonable stand-in - it is
the closest available estimate of "what this product usually sells in this
week of the year" - and is only possible at all because P2.6 extended the
history to multiple years.

**Leakage safety:** both functions here are pure over whatever `pd.Series`
they are given. Every call site passes only a fold's own training-window
slice, never the full history - so an early fold can never be corrected
using a later fold's (future, not-yet-known) years. This is enforced by the
caller, not by this module; there is nothing here that could reach outside
the series it is handed.

**Disclosed fallback:** verified empirically against the real 8-fold,
120-product backtest before choosing this design - out of 5,757
(fold, product) censored-training-week occurrences, 56 (~1%) have zero
same-ISO-week, non-censored comparator *within that fold's own training
window*. Those weeks keep their raw (possibly understated) recorded value
unchanged rather than inventing a number with no basis -
`find_censored_weeks_without_comparator` exists so every caller can report
exactly how often this happens, instead of it passing silently.
"""

from __future__ import annotations

import pandas as pd


def _iso_week(index: pd.Index) -> pd.Series:
    return pd.Series([pd.Timestamp(week).isocalendar().week for week in index], index=index)


def _non_censored_same_iso_week(
    series: pd.Series, was_stocked_out: pd.Series, iso_week: pd.Series, week: pd.Timestamp
) -> pd.Series:
    same_iso_week = iso_week == iso_week.loc[week]
    eligible = same_iso_week & (series.index != week) & ~was_stocked_out
    return series[eligible]


def reconstruct_censored_weeks(series: pd.Series, was_stocked_out: pd.Series) -> pd.Series:
    """Return a copy of `series` with every week flagged `True` in
    `was_stocked_out` replaced by the median of the other, non-censored
    weeks in `series` sharing the same ISO week number. A censored week
    with no such comparator keeps its original value - see
    `find_censored_weeks_without_comparator` to detect and report those.

    `was_stocked_out` is reindexed to `series.index` with missing weeks
    treated as `False`, the same default `weekly_series_by_product`/
    `weekly_stocked_out_by_product` already use for a week absent from the
    source data.

    The replacement is rounded to the nearest whole unit - `units_sold` is a
    whole-piece count (same reasoning `scenarios.build_scenario_demand`
    already applies to a forecast), and an even-sized comparator set's
    median can otherwise land on a `.5` (e.g. `median(10, 11) == 10.5`),
    which also silently downcasts an integer-dtype series one `FutureWarning`
    away from raising outright in a future pandas version - caught by
    actually running this against the real backtest before treating the
    median alone as the fix.
    """
    was_stocked_out = was_stocked_out.reindex(series.index, fill_value=False)
    iso_week = _iso_week(series.index)
    corrected = series.copy()
    for week in series.index[was_stocked_out]:
        comparators = _non_censored_same_iso_week(series, was_stocked_out, iso_week, week)
        if len(comparators) > 0:
            corrected.loc[week] = round(comparators.median())
    return corrected


def find_censored_weeks_without_comparator(
    series: pd.Series, was_stocked_out: pd.Series
) -> pd.Index:
    """Censored weeks in `series` with no same-ISO-week, non-censored
    comparator to reconstruct from - the weeks `reconstruct_censored_weeks`
    leaves at their raw, possibly-understated value. Exists so every caller
    can disclose how often the fallback actually happens, rather than
    silently relying on it being rare."""
    was_stocked_out = was_stocked_out.reindex(series.index, fill_value=False)
    iso_week = _iso_week(series.index)
    return pd.Index(
        [
            week
            for week in series.index[was_stocked_out]
            if len(_non_censored_same_iso_week(series, was_stocked_out, iso_week, week)) == 0
        ]
    )
