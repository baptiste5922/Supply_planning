# Forecast experiment design and results

- **Status:** design fixed in P2.2; validation design amended by P2.6 (208-week history) and P2.7
  (censoring correction); results section (§7) current as of P2.8, re-derived 2026-12-06 (P2.9)
- **Scope:** §1–§6 are the experiment *design*, written before any model was built. §7 is the
  *result*, and is the single home for every forecast and scenario figure in the repository.

§1–§6 fix *what* Phase 2 forecasts and *how it is evaluated*, before any model exists (P2.3). The
goal is to make leakage impossible by construction rather than something a model builder has to
remember to avoid.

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

## 7. Model-quality assessment (after P2.8)

A plain answer to "is the model good enough," kept in one place rather than scattered across
session log entries, so it does not have to be reconstructed from scratch next time the question
comes up (`docs/SESSION_LOG.md`'s 2026-12-01 and 2026-12-06 entries have the full investigations
this section summarises).

**This section is the single home for every forecast and scenario figure in the repository.**
`README.md` quotes the headlines and links here; nothing restates these tables. All values below
were re-derived from `analytics.fct_forecast_backtest` / `analytics.fct_replenishment_scenario`
on 2026-12-06 (P2.9), not carried over from an earlier draft.

### 7.0 The comparison, in full

8 rolling origins × 120 SKUs × 13 weeks × 7 models = 87 360 evaluated forecasts.
Mean demand ≈ 11.5 units/week, so an MAE of 2.59 is ≈ 22% of the mean.

| Model | MAE | R² | What it is |
|---|---|---|---|
| **`holt_winters_52`** | **2.589** | **0.852** | Holt-Winters, real annual period — the winner |
| `seasonal_naive` | 2.880 | 0.822 | "same week last year" — the baseline that matters |
| `croston` | 5.142 | 0.396 | Croston's method for intermittent demand (classic, positively biased) |
| `polynomial` | 5.336 | 0.354 | Polynomial trend |
| `holt_winters_4` | 5.521 | 0.203 | Holt-Winters with the old `seasonal_periods=4` stand-in |
| `holt` | 5.536 | 0.182 | Holt's linear trend, no seasonality |
| `naive` | 5.714 | 0.179 | "same as last week" — the floor |

Two things this table is meant to settle. **A forecast does beat a naive baseline**, by a wide
margin (MAE 2.589 vs 5.714). But **most of that gain is seasonality, not sophistication**:
`seasonal_naive` — one line of pandas — captures 0.822 of the 0.852, and the gap between
`holt_winters_52` and `holt_winters_4` (0.852 vs 0.203) is the same model with the wrong period.
Getting the period right mattered more than choosing the method.

### 7.1 Where accuracy actually stands today

`holt_winters_52` (the best model, P2.3/P2.7) scores **R² = 0.852 overall** — good for weekly,
SKU-level demand (mean demand ≈ 11.5 units/week; MAE 2.59 ≈ 22% of that mean). But the overall
number hides three distinct, independently-diagnosed weak spots, none of which the same fix
resolves:

| Weak spot | Current state | Diagnosed cause |
|---|---|---|
| `was_stocked_out=True` weeks (3.9% of rows) | R² = **−1.48** (worse than predicting the mean) | Structural: the *evaluation target itself* is a censored (understated) number for these weeks — fixing the model cannot fix what it is graded against, see §4. |
| `PACK` family (2,080 rows, mean demand 6.35 units — the lowest-volume family) | R² = **0.27**, far below `NUTRI`'s 0.81 | Not censoring (checked directly — P2.7's fix left this family's R² flat, 0.26→0.27). Low signal-to-noise at low volume: a handful of units of noise is a much larger share of a 6-unit mean than a 26-unit one (`NUTRI`). **Since confirmed directly** — §7.4. |
| 25 of 120 products (~21%) | Negative R² even for the best overall model | Overlaps partly with `PACK`, partly with a few erratic SKUs in other families (e.g. `APPAREL-002`, R² ≈ 0.02 before P2.7). One global model does not fit every SKU's actual demand pattern equally well — tested in §7.3, which helps but does not close it. |

### 7.2 Does a better forecast change the purchasing decision?

Accuracy is not the deliverable; a purchase order is. At the single planning origin tested
(`2026-06-22`, 120 SKUs), each scenario's proposed order quantity is compared against the
`oracle`'s — a perfect-information upper bound, never a usable policy:

| Scenario | Mean absolute order-quantity error vs. the oracle |
|---|---|
| `holt_winters_52` | **0.100** units |
| `seasonal_naive` | 0.167 units |
| `croston` | 1.108 units |
| `naive` | 2.050 units |

The ranking is the same as §7.0's accuracy ranking, which is the point: a better demand forecast
translates into a visibly better purchasing decision, and the best model lands within 0.1 units
of a planner who knew the future. **Only one planning origin was tested** — a scope cut, so this
is a demonstrated mechanism, not a measured long-run average.

### 7.3 Per-product model selection (P2.8, implemented)

The third weak spot above was tested directly. Selecting a champion model per SKU carries a
*selection*-leakage risk distinct from the temporal leakage §5 guards against, so selection is
nested: for each of the 8 folds, each SKU's champion is chosen using only the other 7 folds, then
scored only on the fold held out from that choice (`forecasting/champion_selection.py`;
`tests/test_champion_selection.py` proves a model that is perfect *on* the held-out fold is never
selected for it). Candidate pool: `holt_winters_52`, `holt`, `croston`, `naive`.

| | MAE | R² |
|---|---|---|
| Nested per-SKU champion | **2.536** | **0.856** |
| Always `holt_winters_52` | 2.589 | 0.852 |

A small but real gain. Of 960 (fold, SKU) decisions, **174 switched** away from `holt_winters_52`
(`holt` 99, `croston` 74, `naive` 1), and **160 of those 174 were PACK** — the selection
independently rediscovered the weak spot §7.1 diagnosed. But on PACK, while all 20 SKUs improve,
**0 of 20 reach a positive R²** either way. Model choice is not PACK's root cause; low
signal-to-noise at a 6-unit mean remains the better explanation.

### 7.4 `PACK` is structureless, and what that implies for safety stock

Everything above treats `PACK`'s R² as a model-quality problem. An ad-hoc exploration after P2.8
(`notebooks/PACK_exploration.ipynb`) looked at the raw series instead, and the four measurements
contradict the assumption that put Croston in the candidate set for it:

| Measured on `PACK` | Value | What it rules out |
|---|---|---|
| Share of zero SKU-weeks | **2.2 %**, median gap between sales 1 week | Not intermittent demand — so an intermittent-demand method was never the right tool |
| Coefficient of variation, per SKU | **0.25–0.55** (every SKU) | Not "erratic" by the usual CV > 1 rule |
| Pooled linear fit, `units_sold ~ time` | R² = **0.0007** | No trend to extrapolate |
| ACF, every lag to 52 (lag 52 itself: 0.016) | Inside the ±0.136 white-noise band | No autocorrelation, and **no annual cycle** — the one thing `holt_winters_52` wins on elsewhere |

That makes `PACK` look like noise around a stable, SKU-specific mean. Tested directly with
`models.mean_forecast` (the training window's own mean, repeated) on `PACK` only, keeping
`holt_winters_52` everywhere else: pooled MAE **2.014 → 1.648**, and every `PACK` SKU's R² moves
from the −0.26…−0.82 range to roughly **−0.001…−0.12**. None cross into positive territory — and
that is the *expected signature of the hypothesis being true*, not a failure of it: `r_squared`'s
total-sum-of-squares uses each 13-week test fold's own realised mean while the forecast uses the
training window's mean, so on genuinely structureless data the two differ by ordinary short-sample
noise and R² scatters around zero rather than landing reliably positive.

**The decision-relevant consequence** (`planning/safety_stock.py`,
`notebooks/safety_stock_recommendation.ipynb`): if a series has no learnable structure, the lever
left is not a better model but a correctly-sized buffer. Sizing safety stock from each family's
measured forecast-error spread — `SS = z × residual_std × √lead_time_weeks`, `z = 1.65` (`ASM-08`)
— against the current flat `ASM-03` rule gives a result that inverts the intuition that motivated
the question:

| Family | `ASM-03` today | Measured recommendation | Change | Why |
|---|---|---|---|---|
| `NUTRI` | 2.0 weeks | **0.61 weeks** | −553 units | The family `holt_winters_52` explains *best* (R² 0.814) is the most over-protected: most of its variability is predictable season, leaving little unpredictable residual to buffer |
| `APPAREL` | 3.0 weeks | 1.45 weeks | −606 units | Same mechanism, milder |
| `FOOT` | 3.0 weeks | 1.99 weeks | −605 units | Same mechanism, milder |
| `PACK` | 2.0 weeks | 1.46 weeks | −84 units | The **smallest** proportional cut, despite by far the worst R²: with no trend or season to explain away, its residual spread is close to its raw demand spread, so the flat rule was already nearer to right here than anywhere else |

All four families are currently over-protected, not just `PACK`. The usable lesson is that "it is
noisy, so give it more safety stock" is the wrong framing: what matters is a family's *residual*
variance relative to what its flat assumption already assumed, and a family that is easy to
forecast can be more over-protected by a one-size-fits-all rule than a family that is hard to
forecast.

**Not applied.** `assumptions.DEFAULT_ASSUMPTIONS`, `planning/run.py` and
`forecasting/scenarios.py` all still use the flat `ASM-03` value — scope confirmed with the user,
and recorded as a candidate task in `docs/ROADMAP.md`. These numbers are a recommendation that has
been measured, not a change that has been made.

### 7.5 Possible trajectories (not yet decided or implemented)

Each of these is a real option with a real trade-off — listed here to decide from deliberately,
not to imply any of them is already planned beyond what `docs/ROADMAP.md` records.

- **Family-tiered modelling — partly done, see §7.4.** The mixed construction this bullet used to
  propose as untested (one method for `PACK`, `holt_winters_52` elsewhere) has since been built and
  measured with `mean_forecast`. What remains genuinely untested is a *count-specific* model
  (zero-inflated Poisson or similar) for the low-volume families, and whether the tiering should be
  by family or by measured volume. §7.4's result argues the remaining upside is small: on a series
  with no trend, season or autocorrelation, no model beats the mean by much.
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
- **Accept the current state, disclosed as-is.** Also a legitimate choice: R² 0.856 overall and a
  replenishment decision within 0.1 units of the oracle (§7.2) may already be enough for this
  portfolio's purpose. Documented here so "doing nothing further" is a considered decision, not
  an oversight.
