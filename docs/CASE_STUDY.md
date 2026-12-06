# Case study — one section per roadmap task

Read `README.md` first: it has the pitch, the architecture, the headline results and how to run
everything. **This document is the depth behind it** — what each roadmap task asked, what was
actually found, what was predicted and turned out wrong, and what was deliberately left undone.
One section per task, in the order the work happened.

Three reading rules, because this file is a record rather than a summary:

1. **Dated snapshots are kept, not rewritten.** A result that a later task superseded stays here
   with its original numbers, marked as superseded and pointing at the current value. The
   progression — a 30-week fixture, then 208 weeks, then a censoring correction, then per-SKU model
   selection — *is* the content; collapsing it to the final table would hide the reasoning.
2. **The single home for current figures is elsewhere.** Today's maintained numbers live in
   `BUSINESS_RULES.md` §4.5 (Phase 1 KPIs) and `FORECAST_EXPERIMENT.md` §7 (every forecast and
   scenario figure). Those are the numbers to quote.
3. **Everything here was measured, not asserted.** Where something was assumed rather than
   verified, it says so.

---

## Phase 1 — Supply Planning Control Tower

### P1.6 — Control Tower dashboard

`dashboard/pages/1_Control_Tower.py` (Streamlit) replaces the originally planned Power BI report,
blocked on this platform for the same reason the Phase 2 dashboard already worked around (no
Windows, no work/school Microsoft account — `docs/POWER_BI_REPORT.md` §4.1, kept in full as a
reference spec). Unlike the Phase 2 dashboard, every number here is read **live** from PostgreSQL,
not a saved snapshot — most KPIs reuse the already-validated `analytics` views/tables as-is;
supplier OTIF is the one measure rebuilt in pandas
(`src/supply_planning/planning/reporting.py`), because its view pre-aggregates to one row per
supplier and can no longer be filtered by family or product. Three tabs, matching the original
Power BI page spec one for one: Shortage & Coverage, Capacity (with a 100% overload reference
line), and Supplier Delivery (OTIF).

The Shortage & Coverage tab goes one step further than the Power BI spec: a raw "SKUs with
shortage" count was found, in review, to be near-useless as a planning signal — most of this
sample's SKUs have no confirmed purchase-order receipt anywhere in the 13-week horizon at all,
so with nothing ever added back to stock, a shortage is the guaranteed arithmetic result, not
something a planner can act on. The shortage table is split into **structural** (no confirmed
receipt in the horizon — 96 of 117 shortage SKUs on the sample data, collapsed by default) and
**needs attention** (has a confirmed receipt and still runs short — 21 SKUs, the receipt exists
but is too late or too small). Whether to go further and wire Phase 2's forecast into this
calculation instead of P1.5's raw-actual-demand assumption was discussed and deliberately
deferred — see `docs/ROADMAP.md`'s P1.6 entry.

Run it with `streamlit run dashboard/app.py` (step 12 of `README.md`'s "Getting started") —
Streamlit discovers the page
automatically. Verified by checking the rendered page in a browser against the exact SQL
validation numbers already recorded in `docs/POWER_BI_REPORT.md` §3.4: Weeks of Cover avg
**1.98**, **117** SKUs with shortage, capacity utilisation FOOT/2026-06-15 **122.3%**, supplier
OTIF **71/215 = 33.0%** — all four reconciled exactly.

## Phase 2 — Demand Forecasting & Inventory Optimisation

### P2.1 — Weekly demand EDA

Before any forecast is built, `notebooks/p2_1_demand_eda.ipynb` asks whether
`analytics.fct_demand_actual` is trustworthy enough to learn from: duplicates, missing SKU-weeks,
zero-demand runs, stockout censoring and outliers. Reusable checks live in
`src/supply_planning/eda/demand.py` (unit-tested, no database needed) and are only called from the
notebook against the real data.

Findings on the sample dataset, reproduced identically across two independent re-executions
(`jupyter nbconvert --execute`):

- **0 duplicate SKU-weeks** — the primary key holds, checked directly, not just trusted from the
  schema.
- **1 missing SKU-week** (`APPAREL-001`, 2026-09-21) — matches the known P1.3/P1.4 edge case
  exactly.
- **1 zero-demand run of ≥3 weeks** (`APPAREL-002`, 2026-03-02 to 2026-03-16) — not stocked out,
  so a genuine zero, not censored demand; matches the known P1.3 edge case exactly.
- **4.2% of SKU-weeks flagged `was_stocked_out`** — a real share of recorded demand that likely
  understates true demand and must not be fed to a forecasting model as if it were observed.
- **26 SKU-weeks (0.7%) flagged by a per-product IQR outlier check**, none from the zero-width/
  sparse-demand failure mode that this method is known to have on intermittent series (see the
  notebook §5 for why that check matters before trusting the count).
- **No real product-lifecycle signal.** A raw week-count difference by product exists, but it is
  fully explained by the already-known missing-SKU-week defect above, not a launch/end-of-life
  pattern — confirmed in the notebook, not assumed.

**Business decision closed in P2.1** (`docs/BUSINESS_RULES.md` §6): collection end-of-life is
**not modelled in v1** — the P1.3 generator gives every SKU a full history, so there is no real
end-of-life case in this fixture to design a coverage rule against.

**Updated in P2.6** after the demand history was extended to 208 weeks (~4 years,
2022-10-03 → 2026-09-21; see [P2.6](#p26--extended-demand-history-4-years) below). Re-run on the
richer history, also reproduced identically across two independent re-executions:

- **0 duplicates, 2 missing SKU-weeks** (`APPAREL-001` at both `2026-02-23` and `2026-09-21` —
  the original edge case plus a second, independent one the P2.6 extension's own generator call
  injected).
- **8 zero-demand runs of ≥3 weeks**, up from 1 — expected with 7× more weeks: 2 are the known
  planted edge cases (`APPAREL-002`), the other 6 occur incidentally over 4 years, 3 of them on
  weeks also flagged `was_stocked_out` (a real stockout, not a true zero — worth distinguishing
  before trusting a "zero-demand" count at face value).
- **4.0% stockout-censored** (was 4.2% — statistically the same ~4% generator rate, now measured
  over a larger, more stable sample).
- **84 SKU-weeks (0.3%) IQR-flagged**, down from 0.7% — longer per-product series make the
  quartile estimate more stable, exactly the mechanism §5 of the notebook predicted; still 0
  from the zero-width/sparse-demand failure mode.
- **No real product-lifecycle signal**, confirmed again at the new scale (208 weeks everywhere
  once the two missing-week defects are reconciled).

### P2.2 — Forecast experiment design

`docs/FORECAST_EXPERIMENT.md` fixes, before any model is built: target (`units_sold`), grain
(`product_id` x `week_start_date`), horizon (13 weeks, the business planning horizon), and a
chronological **rolling-origin backtest** (`src/supply_planning/forecasting/split.py`) — never a
random shuffle of weeks.

> **Dated snapshot — written against the 30-week fixture.** Both facts below were superseded by
> P2.6: the history is now 208 weeks and the backtest produces 8 non-overlapping folds
> (104-195 training weeks each). Kept because the gap it names is what motivated P2.6.

Found and disclosed a gap between business intent and the actual data:
`docs/BUSINESS_RULES.md` assumed ~3 years of history to estimate seasonality; the real sample
only covers 30 weeks, so no annual seasonality can be estimated or validated from it. On this
fixture the backtest produces exactly **5 folds** (13-17 training weeks each, always followed by
a 13-week test window).

### P2.3 — Baseline vs. statistical models

`notebooks/p2_3_baseline_vs_statistical.ipynb` compares four models — **naive** (last observed
week repeated), **Holt** (additive trend, no season), **Holt-Winters** (additive trend and
season, `seasonal_periods=4` — an illustrative assumption, not a validated Alpiflow cycle) and
**Croston** (1972 — smooths demand *size* and the *interval* between non-zero weeks separately,
built specifically for intermittent demand; see `src/supply_planning/forecasting/models.py`) —
over the 5 P2.2 backtest folds, 120 products, 13 lead weeks each (31,200 forecast rows total).

**Result, reproduced identically across two independent re-executions:**

> **Dated snapshot — 30-week fixture.** Superseded twice (P2.6's 208-week history, then P2.7's
> censoring correction). Current model comparison: `FORECAST_EXPERIMENT.md` §7.0.

| model | MAE | RMSE | R² |
|---|---|---|---|
| **croston** | **5.67** | **7.60** | **0.51** |
| naive | 6.22 | 8.72 | 0.35 |
| holt | 7.60 | 11.53 | −0.13 |
| holt_winters | 7.81 | 11.81 | −0.18 |

**Croston beats naive on every metric, overall and in every product family** (e.g. NUTRI MAE
10.76 vs. 11.64; PACK 1.74 vs. 2.25) — the one model built specifically for intermittent, zero-
heavy demand is the one that actually improves on the baseline. Holt and Holt-Winters still
score a **negative R²** — worse than simply forecasting each SKU's average demand. The likely
cause, not just an assumption: their training windows are short (13-17 weeks) and demand is
noisy per SKU, so a fitted trend or a `seasonal_periods=4` component picks up noise rather than
a real pattern, and that error compounds over a 13-week horizon — Croston avoids this because it
has no trend/seasonal component to overfit, only a smoothed size and a smoothed interval. Error
is consistently higher on `was_stocked_out` weeks for every model (e.g. croston MAE 10.2 censored
vs. 5.5 observed) — expected, since those weeks are already known to be censored demand (P2.1),
not a model-specific weakness. Croston's own known limitation is disclosed in the code, not
hidden: the classic method is a *positively biased* estimator (Syntetos & Boylan, 2001); the
bias-corrected variant (SBA) was not implemented, so this result is for the textbook method.

**Updated in P2.6** after the demand history was extended to 208 weeks and the backtest folds
redesigned for independence (8 non-overlapping folds, 104-195 training weeks each — see
[P2.6](#p26--extended-demand-history-4-years) below and `docs/FORECAST_EXPERIMENT.md` §3). Two
models were added: **seasonal_naive** (repeat the value from 52 weeks earlier — not computable
at all before P2.6) and **polynomial** (degree-2 regression on the time index, added to test
the user's "would polynomial regression be more accurate?" question empirically rather than by
argument alone). `holt_winters_4` (the old illustrative stand-in) was kept for comparison
against the new, real annual period `holt_winters_52`.

> **Dated snapshot — 208 weeks, before P2.7's censoring correction.** Superseded (`holt_winters_52`
> moved to MAE 2.589 / R² 0.852). Current model comparison: `FORECAST_EXPERIMENT.md` §7.0.

| model | MAE | RMSE | R² |
|---|---|---|---|
| **holt_winters_52** | **2.67** | **3.80** | **0.84** |
| seasonal_naive | 3.04 | 4.42 | 0.79 |
| croston | 5.14 | 7.40 | 0.40 |
| polynomial | 5.33 | 7.70 | 0.35 |
| holt_winters_4 | 5.52 | 8.53 | 0.20 |
| holt | 5.57 | 8.87 | 0.14 |
| naive | 5.82 | 8.80 | 0.15 |

**The extension paid off decisively: a real annual seasonal component (`holt_winters_52`) is
now the clear best model**, with an R² of 0.84 — a dramatic improvement over every model that
had to do without annual seasonality, including the old `holt_winters_4` stand-in it replaces.
`seasonal_naive`, impossible to even compute before P2.6, is the second-best model with zero
fitting at all — just repeating last year's value. Both results confirm the original P2.2/P2.3
diagnosis was correct: the models weren't bad, the fixture was too short to let any of them see
the real pattern.

**The polynomial regression result contradicts the prediction, honestly reported as such.**
Section 2 of the notebook predicted degree-2 extrapolation would diverge (no damping mechanism
beyond the fitted range, unlike exponential smoothing). It did not: the largest polynomial
forecast produced was 50 units against a maximum ever observed of 68, and 0% of its forecasts
exceeded 10x the observed maximum (notebook §6). It still loses to both seasonal-aware models
(MAE 5.33 vs. 2.67) because it has no seasonal component at all, not because it diverged — the
theoretical divergence risk was real in principle but did not materialise on data this bounded
and only mildly trended. A prediction that turns out wrong on the actual data is still worth
reporting exactly as it happened, not quietly adjusted after the fact.

### P2.4 — Replenishment scenarios

`notebooks/p2_4_replenishment_scenarios.ipynb` answers the actual Phase 2 business question
(`docs/PROJECT_BRIEF.md`): does a forecast change a replenishment decision, and by how much?
P1.5's `planning/run.py` disclosed its own stand-in — "until Phase 2 produces a real forecast,
every week of the 13-week horizon ... is read from `analytics.fct_demand_actual`", a perfect-
information cheat. This notebook replaces it and compares four scenarios — **oracle** (the real
future demand, an upper-bound reference point never knowable at a real forecast origin),
**naive**, **holt**, and **croston** — feeding each one's demand into P1.5's **unmodified**
`compute_projected_inventory`/`propose_purchase_order` (`src/supply_planning/forecasting/scenarios.py`).
Forecasting and replenishment stay separate components: only the demand input changes between
scenarios, lead time/MOQ/safety-stock policy are identical.

**Result, reproduced identically across two independent re-executions:** the ranking from P2.3's
demand-forecast error survives once lead time, MOQ and safety stock are applied — the metric
that actually matters for a purchasing decision is **order-quantity error versus the oracle**,
not demand error alone:

> **Dated snapshot — 30-week fixture.** Superseded twice (P2.6, then P2.7). Current scenario
> comparison: `FORECAST_EXPERIMENT.md` §7.2.

| scenario | mean abs. order-quantity error vs. oracle |
|---|---|
| **croston** | **1.24** |
| naive | 2.05 |
| holt | 2.11 |

114-118 of 120 proposed orders are infeasible in every scenario, including the oracle — this
matches the already-known P1.5 limitation below (demand and inventory are generated
independently in this fixture), not a new defect introduced by forecasting. Only one planning
origin (the fold with the most training history) was tested; this is a disclosed scope cut,
not a claim the ranking holds at every origin.

**Updated in P2.6** after the demand history was extended and P2.3's model comparison re-run
(see [P2.6](#p26--extended-demand-history-4-years) below). `holt` and the old `holt_winters_4`
stand-in were dropped — both lost to naive in the re-run P2.3 comparison, so there was no
reason to expect a better replenishment decision from either. **seasonal_naive** and
**holt_winters_52** (the new best model) replace them, at the same planning origin
(2026-06-22, now with 195 training weeks instead of 17):

> **Dated snapshot — before P2.7's censoring correction.** Superseded (the ranking moved to
> 0.100 < 0.167 < 1.108 < 2.050). Current scenario comparison: `FORECAST_EXPERIMENT.md` §7.2.

| scenario | mean abs. order-quantity error vs. oracle |
|---|---|
| **holt_winters_52** | **0.59** |
| seasonal_naive | 0.68 |
| croston | 1.02 |
| naive | 2.05 |

**The P2.3 demand-forecast ranking (`holt_winters_52` < `seasonal_naive` < `croston` < `naive`)
survives again at the replenishment-decision layer, this time by a much wider margin** than the
original 30-week comparison — annual seasonality does not just produce a more accurate weekly
number, it produces a visibly better purchasing quantity. Reproduced identically across two
independent re-executions.

### P2.5 — Reporting dashboard

`dashboard/app.py` (Streamlit) stands in for Power BI, still blocked on this platform
(`docs/POWER_BI_REPORT.md` §4.1). Every number on the dashboard is read from
`analytics.fct_forecast_backtest` and `analytics.fct_replenishment_scenario`
(`sql/007_forecast_evaluation.sql`) — the exact rows the P2.3/P2.4 notebooks wrote
(`src/supply_planning/forecasting/persistence.py`), not a live recomputation. Two tabs: model
comparison (overall/by-family error, actual-vs-forecast chart for any product/fold) and
replenishment scenarios (order counts, feasibility, order-quantity error vs. the oracle). A
"Known limitations" panel is open by default, not buried in a collapsed footnote.

Run it with `streamlit run dashboard/app.py` (step 12 of `README.md`'s "Getting started").
Verified by checking the
underlying computations directly against the saved tables — every number matches the P2.3/P2.4
notebooks exactly on the current (P2.6-extended) data; see [P2.6](#p26--extended-demand-history-4-years)
below for the up-to-date numbers. The page's rendering was confirmed visually by the user on an
earlier version of the data; re-confirm visually after P2.6's changes if that matters to you —
this session's browser-automation access was unavailable to re-check it directly.

### P2.6 — Extended demand history (4 years)

After reviewing the P2.5 dashboard, the user judged the original P2.3 forecasts "not accurate
enough" and asked about polynomial regression; the actual structural issue identified was too
little training history (13-17 weeks per fold), the same gap `docs/FORECAST_EXPERIMENT.md` §3
had already disclosed. `scripts/generate_demand_history_extension.py` prepends 178 new weeks
of synthetic demand before the existing 2026-03-02 window (user-scoped decision: demand history
only, not inventory/capacity/purchase-orders), **without ever regenerating the existing weeks**
(verified exhaustively: all 3,599 original rows are byte-identical in `analytics.fct_demand_actual`
after ingestion, row-by-row, not a spot check — see `docs/SESSION_LOG.md`). The combined history
now spans 208 weeks (~4 years, 2022-10-03 → 2026-09-21).

**P2.1 through P2.5 have all been re-run** on the extended history: duplicated/missing-week/
outlier findings (P2.1), redesigned backtest folds — 8 non-overlapping instead of 5 overlapping
(P2.2), a new best model with real annual seasonality (P2.3, `holt_winters_52`, R² 0.84 vs. the
best pre-extension result of 0.51), the same ranking surviving at the replenishment-decision
layer (P2.4), and the dashboard reading the refreshed tables (P2.5). The one item still open:
the dashboard's rendered page has not been re-confirmed visually against the refreshed numbers
in this session (no browser-automation access available) — its computations were checked
directly instead, and match the notebooks exactly.

### P2.7 — Stockout-censoring correction

Even after P2.6, the user noted the errors were "still huge." Investigating before coding found
the real driver: the backtest's `was_stocked_out` segment had **R² = −1.34** (worse than
predicting the mean) — every model since P2.1/P2.2 was fit on raw, possibly-understated censored
demand, a gap disclosed from the start but never corrected. `src/supply_planning/forecasting/censoring.py`
now corrects a model's **training input only** (never the evaluation target, never the P2.4
oracle scenario) by replacing a censored week with the median of other non-censored years at the
same ISO week, computed only inside that fold's own training window — confirmed leakage-free and,
before committing to the design, confirmed that its disclosed fallback (keep the raw value when no
comparator exists) is actually exercised (~1% of censored training weeks across the real 8-fold
backtest) rather than purely theoretical. Registered as `ASM-12` (`docs/BUSINESS_RULES.md`).

| metric | before P2.7 | after P2.7 |
|---|---|---|
| Overall MAE / R² (`holt_winters_52`) | 2.67 / 0.84 | **2.59 / 0.852** |
| `was_stocked_out=True` segment R² (`holt_winters_52`) | −1.34 | **−1.48** (worse) |
| P2.4 mean abs. order-qty error, `holt_winters_52` | 0.59 | **0.10** |
| P2.4 mean abs. order-qty error, `seasonal_naive` | 0.68 | **0.17** |
| `PACK` family R² / negative-R² SKU count | 0.26 / 24 | 0.27 / 25 (flat) |

**Reported exactly as found, including the part that got worse**: the censored-week segment's
own error increased, because a model now trying to predict *true* demand disagrees more, not
less, with the still-understated recorded actual it is graded against on exactly those weeks —
an expected side effect of fixing a training bias, not a regression to hide. `PACK` and the
SKUs with negative R² were essentially unaffected, confirming their problem was never stockout
censoring — carried forward as an open question (P2.8: would a different model per product do
better than one global model?), not silently folded into this task.

### P2.8 — Per-product ("champion") model selection

P2.7 left an open question: `holt_winters_52` wins overall but never on `PACK`, and 23-25 SKUs
stay at a negative R² even under the best global model. Would letting each SKU pick its own
best-performing model do better than forcing one model on all 120? Picking "whichever model had
the lowest backtest MAE" on the same folds that then score it is optimistic by construction —
a *selection* leakage risk, distinct from P2.1-P2.7's temporal leakage. `src/supply_planning/
forecasting/champion_selection.py` resolves this with a **nested, leave-one-fold-out** scheme:
for each of the 8 rolling-origin folds in turn, the champion per SKU is chosen using only the
*other* 7 folds, then scored only on the one fold held out from that choice — every fold gets a
turn as the honest, never-seen-during-selection test. The candidate pool was deliberately reduced
to `holt_winters_52`, `holt`, `croston`, `naive` (dropping `seasonal_naive`, `holt_winters_4`,
`polynomial`, which are never the lowest-MAE model on more than a handful of SKUs and never on
`PACK`) — a scope cut for legibility, not a compute saving, since nothing here refits a model;
it only re-slices the already-persisted `analytics.fct_forecast_backtest`. Reproducible in
`notebooks/p2_8_champion_model_selection.ipynb`.

| metric | always `holt_winters_52` | nested per-SKU selection |
|---|---|---|
| Overall MAE / RMSE / R² | 2.589 / 3.671 / 0.852 | **2.536 / 3.628 / 0.856** |
| `PACK` family pooled R² | 0.270 | **0.481** |
| `PACK` SKUs with a higher R² than the global model | — | **20/20** |
| `PACK` SKUs reaching a *positive* R² | 0/20 | **0/20** |

**Reported honestly**: per-SKU selection beats the single global model by a small, real margin
(not inflated by leakage), and only 174 of 960 (fold, product) decisions (18%) actually switch
away from `holt_winters_52` — almost all of them on `PACK` (`holt`, `croston`). On `PACK`
specifically, nested selection improves *every single one* of the 20 SKUs over the global model,
but **none of them cross into a positive R²** either way. Model choice helps, but is not the
root cause of `PACK` being hard to forecast with this candidate pool — that remains an open,
disclosed limitation, not something this task fixes.
