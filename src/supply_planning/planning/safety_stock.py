"""Data-driven safety stock recommendation (decision support, not yet wired into
`planning/run.py` or `forecasting/scenarios.py` - confirmed scope with the user).

`ASM-03` (`assumptions.py`) sizes safety stock as a flat "weeks of average demand"
multiplier per family (2-3 weeks), the same for every SKU in a family regardless of
how variable its own demand actually is. `ASM-08` ("service level target") was
registered from the start but never wired into any numeric computation
(`docs/SESSION_LOG.md` flags this gap explicitly) - this module is the first thing
that actually uses it.

`notebooks/PACK_exploration.ipynb` and the mean-forecast test that followed it showed
`PACK` demand has no learnable trend or seasonality - the only lever left for it is
sizing safety stock to the variability actually measured in the backtest. This module
generalises that to every family with one principle: **safety stock should buffer
forecast error, not raw demand** - so its input is each family's own backtested
residual standard deviation (`metrics.residual_std` on `actual - forecast`, from
whichever model that family already uses - `holt_winters_52` for FOOT/APPAREL/NUTRI,
`mean_forecast` for PACK), not a freshly-invented "raw demand std" that would ignore
however much of that variability a model already explains.

**Formula** (classic service-level safety stock):

    safety_stock_units = z * residual_std_per_week * sqrt(lead_time_weeks)

assuming week-to-week forecast errors within the lead time are independent - a
disclosed simplification, not empirically re-verified per family here (P2.8's
exploration confirmed this for PACK specifically; the other families' residuals
are assumed, not proven, to behave similarly once the trend/season is fit out).

`z=1.65` (95% one-sided service level) is `ASM-08`, confirmed with the user as a flat
value for all four families - simplifying and completing the original text, which
specified 95%/98% by family but never gave PACK a number at all.

**Scope, confirmed with the user**: this module only produces a recommendation and a
side-by-side comparison against the current `ASM-03` value. It does not change
`assumptions.DEFAULT_ASSUMPTIONS`, `planning/run.py` (P1.5, already DONE) or the
historical-data generator - all three keep using the existing flat assumption.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

import pandas as pd

SERVICE_LEVEL_Z = 1.65  # ASM-08: 95% one-sided service level, confirmed with the user


def recommend_safety_stock(
    residual_std_by_product: Mapping[str, float],
    average_demand_by_product: Mapping[str, float],
    family_by_product: Mapping[str, str],
    lead_time_weeks: Mapping[str, int],
    current_safety_stock_weeks: Mapping[str, float],
    *,
    z: float = SERVICE_LEVEL_Z,
) -> pd.DataFrame:
    """One row per product in `residual_std_by_product`, comparing the current
    flat `ASM-03` value against a residual-std-based recommendation.

    All five mappings are plain data the caller already has (backtest residuals,
    trailing demand, `dim_product`, `Assumptions.lead_time_weeks`,
    `Assumptions.safety_stock_weeks`) - this function does no I/O and fits no
    model, so it stays trivially testable on hand-built inputs.
    """
    rows = []
    for product_id, std in residual_std_by_product.items():
        family = family_by_product[product_id]
        average_demand = average_demand_by_product.get(product_id, 0.0)
        lead_time = lead_time_weeks[family]
        current_weeks = current_safety_stock_weeks[family]

        recommended_units = z * std * math.sqrt(lead_time)
        recommended_weeks = (
            recommended_units / average_demand if average_demand > 0 else float("nan")
        )
        # `std` can be NaN (e.g. a model that never converged for this SKU on any
        # fold, same situation `champion_selection.py` documents as a disclosed
        # precondition) - `round(nan)` raises `ValueError`, so that case is
        # surfaced as a NaN row instead, not hidden and not a crash.
        recommended_units_rounded = (
            recommended_units if math.isnan(recommended_units) else round(recommended_units)
        )

        rows.append(
            {
                "product_id": product_id,
                "family": family,
                "residual_std": std,
                "average_weekly_demand": average_demand,
                "lead_time_weeks": lead_time,
                "current_safety_stock_weeks": current_weeks,
                "current_safety_stock_units": round(current_weeks * average_demand),
                "recommended_safety_stock_weeks": recommended_weeks,
                "recommended_safety_stock_units": recommended_units_rounded,
            }
        )
    return pd.DataFrame(rows)
