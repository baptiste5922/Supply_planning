# Forecast experiment design (P2.2)

This document fixes *what* Phase 2 forecasts and *how it is evaluated*, before any model is
built (P2.3). The goal is to make leakage impossible by construction rather than something a
model builder has to remember to avoid.

## 1. Target and grain

- **Target:** `units_sold` from `analytics.fct_demand_actual` — unchanged, not corrected for
  stockout censoring (see §4).
- **Grain:** `product_id` × `week_start_date`, the grain already decided in P1.1
  (`docs/DATA_DICTIONARY.md` §4). Forecasting at a coarser grain (family or portfolio total) is
  out of scope — the replenishment decision in P2.4 is made per SKU, so the forecast must be too.

## 2. Horizon

**13 weeks**, multi-step, matching the planning horizon already fixed in
`docs/BUSINESS_RULES.md` §3 (longest supplier lead time plus a decision margin). This is a
business constraint, not a modelling convenience: a planner needs the full 13-week curve, not
only next week's number, because the lead-time-ahead weeks are exactly where a purchase order
placed today would land.

Forecast accuracy must therefore be evaluated **at every lead week (1 to 13) separately**, not
only on average — a model that is accurate at lead week 1 and useless at lead week 13 is not
equivalent to one with uniform error across the horizon, even if their average error matches.

## 3. Forecast origin and validation strategy

**Chronological rolling-origin backtesting** — never a random shuffle of weeks. A forecast
origin is the last week a model may see before predicting the following 13 weeks.

### The data constraint

`docs/BUSINESS_RULES.md` §3 states the intended history as "2024-W01 → current week, ~3 years,
enough annual cycles to estimate seasonality." The actual sample fixture generated in P1.3 only
covers **30 weeks** (confirmed in the P2.1 EDA). This is a real gap between the business design
and the synthetic data available to build against — disclosed here rather than silently worked
around. Two consequences follow directly:

- **No annual seasonality can be estimated or validated** from this fixture, regardless of model
  choice. Any seasonal model built in P2.3 is evaluated on short-term pattern fit only; a claim
  about yearly seasonality would not be testable with this data.
- **A single 80/20 split cannot be trusted.** With 30 weeks and a 13-week horizon, one split
  leaves at most one 13-week test window — a single number with no sense of its own variance.

### The chosen design

Rolling-origin backtest, implemented in `src/supply_planning/forecasting/split.py`
(`rolling_origin_splits`):

- **Minimum training window:** 13 weeks (symmetric with the horizon — a model is never asked to
  predict further ahead than it has history behind it).
- **Step between origins:** 1 week.
- **Result on the current 30-week fixture:** exactly **5 origins**, with training windows of
  13, 14, 15, 16 and 17 weeks, each followed by its own 13-week test window. Verified by
  `tests/test_forecast_split.py`.

Five backtest folds is thin — explicitly logged as a limitation, not presented as a robust
estimate of error variance. The alternative (an 8-week minimum training window, 10 origins) was
considered and rejected: the extra folds would have trained on as few as 8 weeks of history,
making the earliest folds unrepresentative of how the model will behave once deployed with a
full planning horizon of lead time behind it. If more weeks of real or synthetic history become
available later, re-running `rolling_origin_splits` with the same parameters automatically
produces more folds — no redesign needed.

## 4. Stockout censoring

`was_stocked_out` (`docs/DATA_DICTIONARY.md` §4, decided in P1.3) marks a week whose recorded
`units_sold` may understate true demand. **Decision: `units_sold` is used as the modelling
target unchanged — it is never imputed or scaled up for a censored week.** There is no reliable
basis in this project for reconstructing unconstrained demand (no price/promotion elasticity
model, no substitute-product signal); inventing an uncensoring rule here would be exactly the
kind of silently-invented business rule the project's working method forbids.

Instead:
- `was_stocked_out` is a candidate **lagged feature** for P2.3 (only its *past* values — see §5).
- Forecast error in P2.3 must be reported **segmented by `was_stocked_out`** (censored vs.
  observed weeks), not only as one blended metric, so a reader can see whether error is
  concentrated in the weeks we already know are unreliable.

## 5. Leakage risks

| Risk | Rule |
|---|---|
| Per-SKU features (lags, rolling means) | Recomputed per fold using only `train_weeks`; never computed once over the full history and then split. |
| `was_stocked_out` for the *target* week | Not available at forecast time for a future week — only its lagged (past) values may be used as a feature. |
| The known missing SKU-week (`APPAREL-001`, `docs/DATA_DICTIONARY.md` §4) | Must be handled by one fixed rule (e.g. treated as a true gap, not silently filled with 0) applied identically inside every fold — not patched per-fold. The rule itself is a P2.3 decision; this document only requires that whatever rule is chosen is applied consistently. |
| IQR outlier flags from the P2.1 EDA | Computed over the *full* history for exploration only. A model's own outlier handling (if any) must be refit per fold on `train_weeks`, never reuse the full-history flags, or test-period information leaks into training. |
| Calendar weeks | `rolling_origin_splits` fails loudly (raises) on unsorted or duplicate input rather than silently sorting it — a caller passing a wrong calendar is a bug to surface, not paper over. |

## 6. Out of scope for P2.2

- Choosing or fitting any model (baseline or statistical) — that is P2.3.
- Deciding the missing-SKU-week imputation rule — referenced in §5 but decided in P2.3, where it
  can be evaluated against an actual model's sensitivity to it.
- Replenishment logic (lead time, stock position, order quantities) — P2.4, and deliberately a
  separate component from the forecast itself.
