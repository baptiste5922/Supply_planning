"""Per-SKU model selection without selection leakage (P2.8).

P2.3 showed one global model (`holt_winters_52`) wins on most SKUs but never
on PACK (`docs/ROADMAP.md` P2.8 trigger) - the user's follow-up question was
whether letting each SKU use its own best-performing model would do better,
especially for the 23 SKUs (concentrated in PACK) that stay at a negative R²
even under the best *global* model.

Picking "whichever candidate had the lowest MAE" on the same folds that then
score it is a different kind of leakage than P2.1-P2.7's temporal leakage:
the selection has already seen the answer on the data it is about to be
judged on, so its reported accuracy is optimistic by construction. The fix
here is a **nested, leave-one-fold-out** scheme (confirmed with the user
before implementing, same as `censoring.py`'s design): for each of the 8
existing rolling-origin folds in turn, the champion per SKU is chosen using
only the *other* 7 folds, then scored only on the one fold held out from that
choice. Every fold gets its turn as the honest, never-seen-during-selection
test - the same "do not use the future to judge the past" discipline as
`split.py`, just applied to model choice instead of model fitting.

**Candidate pool, decided with the user**: `holt_winters_52`, `holt`,
`croston`, `naive` - not all 7 models P2.3-P2.6 tested. `seasonal_naive`,
`holt_winters_4` and `polynomial` are dropped from the *selection* candidate
set because, on the full 120-SKU backtest, none of them is ever the
lowest-MAE model on more than a handful of SKUs and never on PACK
specifically - `docs/SESSION_LOG.md`'s P2.8 entry has the exact counts. This
is a deliberate scope cut, not a compute-saving one: reusing the already-
persisted `analytics.fct_forecast_backtest` means no model is ever refit
here, so a larger pool would cost nothing extra to *run* - it is dropped to
keep the champion-selection story legible, while keeping both models that
actually win on PACK (`holt`, `croston`).

**Precondition, not defensively checked**: the candidate pool must contain
at least one model that never returns `NaN` for any product (`naive` always
qualifies - it only repeats the last training observation). Without that,
every candidate's MAE could be `NaN` for some SKU's selection pool and
`idxmin` would have nothing left to pick from. This is a property of the
pool the caller chooses, not a runtime input to validate.

**Disclosed, not silently handled**: the model selected for a held-out fold
can still itself return `NaN` for that specific fold (e.g. `holt_winters_52`
failing to converge on that one fold's training window) - that row is kept
as `NaN`, exactly like every other model-fit failure in this codebase
(`models._fit_and_forecast`), rather than silently substituted. Count how
often this happens from the returned table's own `forecast` column rather
than hiding it behind a helper.
"""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from .metrics import summarize_errors


def _select_champion_per_product(selection_pool: pd.DataFrame) -> pd.Series:
    """Lowest-MAE candidate model per `product_id`, computed only on
    `selection_pool` (already restricted to one held-out fold's *other*
    folds by the caller - this function has no notion of folds at all,
    so it cannot itself leak one in)."""
    error_by_product_model = summarize_errors(selection_pool, ["product_id", "model"])
    winning_rows = error_by_product_model.loc[
        error_by_product_model.groupby("product_id")["mae"].idxmin()
    ]
    return winning_rows.set_index("product_id")["model"]


def nested_champion_backtest(
    results: pd.DataFrame, candidate_models: Sequence[str]
) -> pd.DataFrame:
    """Leave-one-fold-out champion selection over `results` (the long-format
    table `evaluate.run_backtest` produces), restricted to `candidate_models`.

    For each fold (`origin_week`) present in `results`, the champion model
    per `product_id` is chosen using every *other* fold, then that SKU's
    rows for the held-out fold, under the selected model only, are kept.
    The returned table has the same columns as `results` - `model` records
    whichever model was actually selected for that (fold, product) pair, so
    the output can be fed straight into `metrics.summarize_errors` and
    compared directly against filtering `results` down to one fixed model
    (e.g. `model == "holt_winters_52"`) over the same folds.
    """
    candidate_results = results[results["model"].isin(candidate_models)]
    held_out_frames = []
    for held_out_fold in sorted(candidate_results["origin_week"].unique()):
        selection_pool = candidate_results[candidate_results["origin_week"] != held_out_fold]
        champion_by_product = _select_champion_per_product(selection_pool)

        held_out_rows = candidate_results[candidate_results["origin_week"] == held_out_fold]
        for product_id, champion_model in champion_by_product.items():
            held_out_frames.append(
                held_out_rows[
                    (held_out_rows["product_id"] == product_id)
                    & (held_out_rows["model"] == champion_model)
                ]
            )
    return pd.concat(held_out_frames, ignore_index=True)
