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

### The data constraint — resolved in P2.6

`docs/BUSINESS_RULES.md` §3 states the intended history as "2024-W01 → current week, ~3 years,
enough annual cycles to estimate seasonality." The sample fixture generated in P1.3 only ever
covered **30 weeks** (confirmed in the original P2.1 EDA) — a real, disclosed gap between the
business design and the synthetic data available to build against.

**P2.6 closed this gap**: `scripts/generate_demand_history_extension.py` prepended 178 weeks of
synthetic demand history (without ever regenerating the original 30 weeks — verified
byte-identical, `docs/SESSION_LOG.md` 2026-11-30), bringing the fixture to **208 weeks (~4
years), 2022-10-03 → 2026-09-21**. The two consequences below, both true for the original
30-week fixture, no longer hold:

- ~~No annual seasonality can be estimated or validated.~~ **Now testable**: 208 weeks is enough
  for a true annual seasonal period (`seasonal_periods=52`) to have at least two full cycles
  behind every fold's training window (see the redesigned folds below).
- ~~A single 80/20 split cannot be trusted.~~ **Still true as stated, but now moot** — there is
  enough history for multiple genuinely independent (non-overlapping) folds, not just a single
  split.

### The chosen design — original (30 weeks, superseded)

For the record: minimum training window 13 weeks, step 1 week, horizon 13 weeks → 5 heavily
**overlapping** origins (each origin's 13-week test window shared up to 12 weeks with its
neighbour) on the 30-week fixture. Disclosed at the time as "thin... not a robust estimate of
error variance." Superseded by the redesign below once more history existed — exactly the
"no redesign needed, just more data" escape hatch this document already anticipated.

### The chosen design — P2.6 (208 weeks)

Same function, `src/supply_planning/forecasting/split.py` (`rolling_origin_splits`), different
parameters now that there is enough history to choose them for statistical independence rather
than sheer survival:

- **Minimum training window: 104 weeks (2 years).** Chosen specifically so a Holt-Winters model
  with `seasonal_periods=52` has at least two full annual cycles behind *every* fold's training
  window, not just the later ones — the same requirement §3's old design could not meet at all.
- **Step between origins: 13 weeks — equal to the horizon.** This is the real improvement over
  the old design: test windows no longer overlap. Each of the 8 folds below evaluates a
  genuinely different 13-week period, so the spread of error across folds is now an honest
  signal about variability across time (including across seasons), not an artefact of nearly
  re-testing the same weeks 5 times.
- **Result: exactly 8 non-overlapping origins**, training windows growing from 104 to 195
  weeks, test windows spanning 2024-09-30 through 2026-09-21 (covering two full autumn/winter
  cycles and parts of two spring/summer ones — real seasonal variety, not assumed). Verified by
  running `rolling_origin_splits(weeks, horizon=13, min_train_weeks=104, step=13)` directly
  against the live calendar.

| fold | train weeks | test start | test end |
|---|---|---|---|
| 1 | 104 | 2024-09-30 | 2024-12-23 |
| 2 | 117 | 2024-12-30 | 2025-03-24 |
| 3 | 130 | 2025-03-31 | 2025-06-23 |
| 4 | 143 | 2025-06-30 | 2025-09-22 |
| 5 | 156 | 2025-09-29 | 2025-12-22 |
| 6 | 169 | 2025-12-29 | 2026-03-23 |
| 7 | 182 | 2026-03-30 | 2026-06-22 |
| 8 | 195 | 2026-06-29 | 2026-09-21 |

Still disclosed honestly: 8 folds is better than 5 overlapping ones, but still not a large
sample for estimating error *variance* precisely — read fold-to-fold spread as indicative, not
as a tight confidence interval.

## 4. Stockout censoring

`was_stocked_out` (`docs/DATA_DICTIONARY.md` §4, decided in P1.3) marks a week whose recorded
`units_sold` may understate true demand. **Decision, unchanged since P2.2: the evaluation
target (the `actual` a forecast is graded against) is `units_sold` as recorded, never imputed or
scaled up for a censored week.** There is no reliable basis in this project for reconstructing
*unconstrained* demand with certainty (no price/promotion elasticity model, no substitute-product
signal) - inventing an uncensoring rule for the number a model is *graded against* would be
exactly the kind of silently-invented business rule the project's working method forbids.

**Revised in P2.7, after the P2.6 re-run showed the real cost of leaving this alone:** the
`was_stocked_out` segment of the backtest had R² = −1.34 - every model's *training input* was
being fit on the same understated numbers, systematically biasing every forecast low. A model's
training input (never the evaluation target, never the oracle scenario) is now corrected via
`ASM-12` (`docs/BUSINESS_RULES.md` §5) before fitting - median of other non-censored years at the
same ISO week, computed only inside that fold's own training window. The result, reported exactly
as found: overall accuracy and the P2.4 replenishment decision both improved (the latter
dramatically), but the censored-week *segment itself* got measurably worse (R² −1.34→−1.48) - a
model now trying to predict true demand disagrees more, not less, with the still-understated
actual it is scored against on exactly those weeks. This is expected, not a bug: see the P2.7
session log entry for the full numbers.

- `was_stocked_out` remains a candidate **lagged feature** for a future task (only its *past*
  values — see §5) - P2.7 did not add this, it only fixed the training-input bias.
- Forecast error must still be reported **segmented by `was_stocked_out`** (censored vs.
  observed weeks) - if anything, P2.7 makes this segmentation more important to keep reporting,
  since the two segments now move in opposite directions.

## 5. Leakage risks

| Risk | Rule |
|---|---|
| Per-SKU features (lags, rolling means) | Recomputed per fold using only `train_weeks`; never computed once over the full history and then split. |
| `was_stocked_out` for the *target* week | Not available at forecast time for a future week — only its lagged (past) values may be used as a feature. |
| The known missing SKU-week (`APPAREL-001`, `docs/DATA_DICTIONARY.md` §4) | Must be handled by one fixed rule (e.g. treated as a true gap, not silently filled with 0) applied identically inside every fold — not patched per-fold. The rule itself is a P2.3 decision; this document only requires that whatever rule is chosen is applied consistently. |
| IQR outlier flags from the P2.1 EDA | Computed over the *full* history for exploration only. A model's own outlier handling (if any) must be refit per fold on `train_weeks`, never reuse the full-history flags, or test-period information leaks into training. |
| Calendar weeks | `rolling_origin_splits` fails loudly (raises) on unsorted or duplicate input rather than silently sorting it — a caller passing a wrong calendar is a bug to surface, not paper over. |
| Censored-training-week reconstruction (`ASM-12`, P2.7) | `censoring.reconstruct_censored_weeks` only ever sees the `pd.Series` slice a caller passes it - every call site passes exactly that fold's own `train_weeks` slice, never the full history, so an early fold can never be corrected using a later fold's (future) years. |

## 6. Out of scope for P2.2

- Choosing or fitting any model (baseline or statistical) — that is P2.3.
- Deciding the missing-SKU-week imputation rule — referenced in §5 but decided in P2.3, where it
  can be evaluated against an actual model's sensitivity to it.
- Replenishment logic (lead time, stock position, order quantities) — P2.4, and deliberately a
  separate component from the forecast itself.

## 7. Model-quality assessment and possible trajectories (after P2.7)

A plain answer to "is the model good enough," kept in one place rather than scattered across
session log entries, so it does not have to be reconstructed from scratch next time the question
comes up (`docs/SESSION_LOG.md`'s 2026-12-01 entries have the full investigation this section
summarises).

### 7.1 Where accuracy actually stands today

`holt_winters_52` (the best model, P2.3/P2.7) scores **R² = 0.852 overall** — good for weekly,
SKU-level demand (mean demand ≈ 11.5 units/week; MAE 2.59 ≈ 22% of that mean). But the overall
number hides three distinct, independently-diagnosed weak spots, none of which the same fix
resolves:

| Weak spot | Current state | Diagnosed cause |
|---|---|---|
| `was_stocked_out=True` weeks (3.9% of rows) | R² = **−1.48** (worse than predicting the mean) | Structural: the *evaluation target itself* is a censored (understated) number for these weeks — fixing the model cannot fix what it is graded against, see §4. |
| `PACK` family (2,080 rows, mean demand 6.35 units — the lowest-volume family) | R² = **0.27**, far below `NUTRI`'s 0.81 | Not censoring (checked directly — P2.7's fix left this family's R² flat, 0.26→0.27). Most likely low signal-to-noise at low volume: a handful of units of noise is a much larger share of a 6-unit mean than a 26-unit one (`NUTRI`). Not yet confirmed beyond this hypothesis. |
| 25 of 120 products (~21%) | Negative R² even for the best overall model | Overlaps partly with `PACK`, partly with a few erratic SKUs in other families (e.g. `APPAREL-002`, R² ≈ 0.02 before P2.7). One global model does not fit every SKU's actual demand pattern equally well — P2.8's open question. |

### 7.2 Possible trajectories (not yet decided or implemented)

Each of these is a real option with a real trade-off — listed here to decide from deliberately,
not to imply any of them is already planned beyond what `docs/ROADMAP.md` records.

- **P2.8 — per-product ("champion") model selection.** Already scoped as the next task. Directly
  targets the third weak spot above. Main risk: selecting each product's best model using the
  same folds that also judge the final result is a *selection*-leakage risk, distinct from the
  temporal leakage §5 already guards against — needs its own held-out or nested split, not just
  "pick whichever model had the lowest backtest MAE."
- **Family- or volume-tiered modelling.** A narrower version of P2.8: instead of a full per-SKU
  champion search, test whether a method built for low-count series (Croston is already in the
  candidate set; a zero-inflated or count-specific model is not) does better specifically for
  `PACK` and other low-volume SKUs, while leaving `holt_winters_52` as the default elsewhere.
  Smaller in scope than P2.8, could be a first, cheaper step before a full per-SKU search.
  Untested — presented as a hypothesis, not a result.
- **True demand-uncensoring for the evaluation target.** Would directly address the first weak
  spot (not just the training input, which P2.7 already fixed). Deliberately **not** pursued:
  §4 already rules this out for the evaluation target specifically — there is no price/promotion
  elasticity or substitute-product signal in this dataset to ground such a correction, and
  inventing one would be exactly the silently-invented business rule the project's working
  method forbids. Listed here so the option is visible, not silently dropped.
- **Additional features (e.g. lagged `was_stocked_out`, calendar effects beyond annual
  seasonality).** §4 already names lagged `was_stocked_out` as a candidate feature nobody has
  implemented yet — distinct from P2.7 (which only touched the training *values*, never added a
  feature). Would need its own leakage check (§5's pattern) before any result from it is trusted.
- **Accept the current state, disclosed as-is.** Also a legitimate choice: R² 0.852 overall and a
  replenishment decision within 6 units of the oracle (P2.7's real finding) may already be enough
  for this portfolio's purpose. Documented here so "doing nothing further" is a considered
  decision, not an oversight.
