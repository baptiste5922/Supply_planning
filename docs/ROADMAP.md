# Roadmap

Status values: `TODO`, `IN_PROGRESS`, `BLOCKED`, `DONE`. Do not mark a task DONE until its acceptance criteria are satisfied.

## Phase 0 — Setup and project understanding (6–10 hours)

### P0.1 — Define the fictional business and decisions
- Status: DONE (2026-10-19)
- Deliverable: `docs/BUSINESS_RULES.md`
- Acceptance criteria:
  - Company, product families, planning grain and users are described.
  - At least five business questions are listed.
  - All invented values are labelled as assumptions.

### P0.2 — Create repository and Python environment
- Status: DONE (2026-10-19)
- Deliverable: initial folders, dependency file, `.env.example`, `.gitignore`
- Acceptance criteria:
  - Clean environment can be created from README instructions.
  - Secrets and raw private data are excluded by `.gitignore`.
  - A minimal smoke test runs.

### P0.3 — Learn the data flow
- Status: DONE (2026-10-20)
- Deliverable: `docs/ARCHITECTURE.md`
- Acceptance criteria:
  - Diagram shows source → Python → PostgreSQL → Power BI.
  - Odoo is shown as an optional operational source for Phase 3.
  - Responsibilities and source-of-truth decisions are documented.

## Phase 1 — Supply Planning Control Tower (35–50 hours)

### P1.1 — Define data grain, dictionary and KPI rules
- Status: DONE (2026-10-21)
- Deliverables: `docs/DATA_DICTIONARY.md`, `docs/BUSINESS_RULES.md`
- Acceptance criteria:
  - Product, date/week, sales, inventory, purchase/supply and capacity fields are defined.
  - Units, grain, keys and missing-data rules are explicit.
  - Inventory and delivery KPIs have formulas and caveats.

### P1.2 — Design PostgreSQL schema
- Status: DONE (2026-10-29)
- Deliverables: versioned SQL under `sql/`
- Acceptance criteria:
  - Primary/foreign keys and relevant constraints are defined.
  - Table grain is documented.
  - Schema can be created on a fresh development database.
  - No Odoo internal tables are modified.

### P1.3 — Build a small synthetic dataset
- Status: DONE (2026-11-01)
- Deliverables: deterministic data generator and small sample fixture
- Acceptance criteria:
  - Re-running generation produces reproducible records.
  - Includes normal cases and documented edge cases.
  - Data is clearly labelled synthetic.

### P1.4 — Implement ingestion and quality checks
- Status: DONE (2026-11-01)
- Deliverables: reusable Python modules under `src/`
- Acceptance criteria:
  - Ingestion is logged and reports row counts.
  - Invalid records are reported rather than silently discarded.
  - Duplicate and missing-key checks exist.
  - At least one automated test covers a failure case.

### P1.5 — Calculate planning KPIs and exceptions
- Status: DONE (2026-11-06)
- Deliverables: SQL/Python logic and tests
- Acceptance criteria:
  - Demand, supply, capacity and projected inventory are distinguishable.
  - Coverage and shortage definitions are documented.
  - Results match hand-calculated examples.
  - Zero demand and missing lead-time behaviour are tested.

### P1.6 — Build the Control Tower report (Streamlit, replacing Power BI)
- Status: DONE (2026-12-06)
- Deliverables: `dashboard/pages/1_Control_Tower.py`, `src/supply_planning/planning/reporting.py`
  (`tests/test_planning_reporting.py`)
- Acceptance criteria:
  - Product/time filtering works.
  - KPI definitions and units are visible.
  - Important measures reconcile to SQL.
  - Synthetic data is disclosed.
- History: the original deliverable was a Power BI report. Its semantic model, DAX measures and
  page specification were written and SQL-validated (`docs/POWER_BI_REPORT.md` §1–§3, still kept
  in full as documentation), but **two build paths were tried and both were genuinely blocked**,
  not just inconvenient — `docs/POWER_BI_REPORT.md` §4.1: (a) Power BI Desktop requires Windows,
  not available on this Mac; (b) Power BI Service (`app.powerbi.com`) requires a work/school
  Microsoft account, and the user only has a personal email. The task sat `BLOCKED` from
  2026-11-22 until this session, when the user asked to replace the Power BI phase with a
  Streamlit dashboard instead — the same substitution already made for Phase 2 (P2.5), for the
  same environmental reason.
- What changed from the Power BI spec: Streamlit queries PostgreSQL live rather than importing a
  snapshot, so most KPIs are read directly from the already-validated `analytics` views/tables
  instead of being reimplemented as a DAX measure. The one exception is supplier OTIF
  (`v_supplier_otif` pre-aggregates to one row per supplier and can't be filtered by family/
  product any further) — its formula is rebuilt in pandas
  (`reporting.otif_by_supplier`, unit-tested against the view's exact rules: 0-day tolerance
  `ASM-06`, `cancelled_by_alpiflow` excluded from the denominator). The three report pages, their
  filters and every disclosure text box from `docs/POWER_BI_REPORT.md` §3 are reproduced as three
  Streamlit tabs.
- Verified: the dashboard's numbers were checked live in a browser against SQL run directly
  against the `analytics` schema — all four KPIs reconciled exactly (the values are in
  `docs/BUSINESS_RULES.md` §4.5, their single home; not restated here). One real
  bug was caught and fixed during this check: the Weeks of Cover KPI card first averaged
  `reporting.weeks_of_cover_by_family`'s per-family averages (1.87, wrong — silently re-weights
  every family equally) instead of averaging every selected SKU's row directly (1.98, matches the
  DAX measure's definition) — `tests/test_planning_reporting.py` does not cover this distinction
  at the dashboard-page level, only within the reporting module, so this class of bug is still
  only caught by the live reconciliation check, not by the test suite.
  `PYTHONPATH=src python -m pytest` → 175 passed (171 + 4 new).
- Follow-up (same session, user feedback): a raw "117 SKUs with shortage" count was flagged as
  near-useless as a planning signal — 96 of those 117 have **no confirmed purchase-order receipt
  anywhere in the 13-week horizon**, so with nothing ever added back to stock a shortage is the
  guaranteed arithmetic result, not something a planner can act on. Considered and explicitly
  **deferred**: wiring Phase 2's forecast (or the measured safety-stock recommendation from the
  2026-12-06 ad hoc session) into `planning/run.py`'s demand assumption — a real fix, but a larger
  task that would change a `DONE` P1.5 deliverable and blur the forecasting/replenishment
  separation P2.4 deliberately maintained; left for a future roadmap task if wanted. Implemented
  instead, in-scope for P1.6: `reporting.shortage_overview` gained a `has_confirmed_receipt`
  column (tested, `tests/test_planning_reporting.py`), and the dashboard splits the shortage table
  into "structural" (no confirmed receipt — 96 SKUs, collapsed by default) and "needs attention"
  (has a confirmed receipt and still runs short — 21 SKUs). Re-verified live in the browser after
  the change. `PYTHONPATH=src python -m pytest` → 176 passed.
- Second follow-up (same session): the user asked what the per-SKU "Projected shortage over
  time" line chart actually represented, since no model (not even an average) was visibly being
  fitted anywhere. Answer: it isn't a forecast at all - the chart replayed
  `fct_projected_inventory.projected_shortage_units`, whose demand input is read straight from
  `analytics.fct_demand_actual` for the "future" weeks too (`planning/run.py`'s own docstring:
  "until Phase 2 produces a real forecast... every week... is read from
  `analytics.fct_demand_actual`") - i.e. it silently assumed perfect knowledge of future demand,
  the same idea as P2.4's `oracle` scenario, just unlabelled here. Offered three options (label
  it clearly, remove it, or leave as-is); the user chose to **remove the chart**
  (`dashboard/pages/1_Control_Tower.py`: dropped the per-product selector and the chart block).
  The same caveat still technically applies to every other number on this tab (Weeks of Cover,
  shortage counts, the needs-attention/structural split) - not addressed here, same deferred
  "wire P2's forecast into P1.5" task noted above covers it. `PYTHONPATH=src python -m pytest` →
  176 passed (no test covered the removed chart, since it had no reusable function behind it).

### P1.7 — Publish and explain milestone
- Status: DONE (2026-11-22)
- Acceptance criteria:
  - README includes setup, architecture, demo and limitations.
  - User can explain the data model, one SQL query and three KPIs.
  - Reviewer agent has no unresolved blockers.

## Phase 2 — Demand Forecasting & Inventory Optimisation (30–45 hours)

### P2.1 — Build weekly demand dataset and perform EDA
- Status: DONE (2026-11-25); re-run on the P2.6-extended history (2026-11-30)
- Acceptance criteria:
  - Duplicates, missing periods, zero sales and outliers are investigated.
  - Product lifecycle and stockout-censored sales limitations are considered.
  - EDA notebook is reproducible; reusable functions live in `src/`.
- Re-run finding (P2.6, 208 weeks vs. the original 30): 2 missing SKU-weeks, 8 zero-demand
  runs (up from 1, 6 incidental), 4.0% censored (was 4.2%), 0.3% IQR-flagged (was 0.7%, more
  stable on longer series) - see README.md "P2.1 — Weekly demand EDA" and the 2026-11-30
  session log entry.

### P2.2 — Define forecast experiment
- Status: DONE (2026-11-26)
- Deliverables: `docs/FORECAST_EXPERIMENT.md`, `src/supply_planning/forecasting/split.py`
- Acceptance criteria:
  - Target, grain, horizon and forecast origin are explicit.
  - Chronological validation is used.
  - Leakage risks are documented.

### P2.3 — Implement baseline and statistical model
- Status: DONE (2026-11-27)
- Deliverables: `src/supply_planning/forecasting/{models,metrics,evaluate}.py`,
  `notebooks/p2_3_baseline_vs_statistical.ipynb`
- Acceptance criteria:
  - Seasonal naïve or other appropriate simple baseline is evaluated.
  - At least one suitable statistical model is compared.
  - MAE/RMSE are calculated at documented grains.
  - MAPE is used only with caveats if relevant.
  - Model performance is reported by relevant segments where feasible.
- Finding (original, 30-week fixture): the naive baseline beat both Holt and Holt-Winters on
  every metric; Croston's method (added 2026-11-28), built specifically for intermittent
  demand, beat naive in turn on every metric and every family.
- Re-run finding (P2.6, 208-week fixture, 8 redesigned non-overlapping folds, 2026-11-30):
  `holt_winters_52` (a real annual seasonal period, finally testable) is the clear best model
  (MAE 2.67, R² 0.84); `seasonal_naive` (also newly computable) is second-best with no fitting
  at all. The user's polynomial-regression question was tested empirically - it did not
  diverge as predicted on this data, but still loses to both seasonal-aware models. See the
  2026-11-27/28/30 session log entries.
- **These two findings are dated snapshots, superseded by P2.7's censoring correction** (which
  moved `holt_winters_52` to MAE 2.589 / R² 0.852). The current, maintained model comparison is
  `docs/FORECAST_EXPERIMENT.md` §7.0 — read that for today's numbers.

### P2.4 — Translate forecast into planning scenarios
- Status: DONE (2026-11-29)
- Deliverables: `src/supply_planning/forecasting/scenarios.py`,
  `notebooks/p2_4_replenishment_scenarios.ipynb`
- Acceptance criteria:
  - Forecasting and replenishment policy remain separate components.
  - Lead time, current stock and inbound supply are accounted for where data exists.
  - At least three scenarios are compared.
  - Assumptions are configurable.
- Finding (original, 30-week fixture): order-quantity error vs. the oracle preserved P2.3's
  demand-forecast ranking (croston 1.24 < naive 2.05 < holt 2.11 mean absolute units) at the one
  planning origin tested.
- Re-run finding (P2.6, 208-week fixture, scenario set updated to oracle/naive/seasonal_naive/
  holt_winters_52/croston, same origin 2026-06-22 now with 195 training weeks, 2026-12-01): the
  P2.3 ranking survives at the replenishment-decision layer by a much wider margin -
  holt_winters_52 0.59 < seasonal_naive 0.68 < croston 1.02 < naive 2.05 mean absolute units.
  See the 2026-11-29/2026-12-01 session log entries.
- **Both findings above are dated snapshots, superseded by P2.7** (which moved the ranking to
  0.100 < 0.167 < 1.108 < 2.050). The current, maintained table is
  `docs/FORECAST_EXPERIMENT.md` §7.2.

### P2.5 — Integrate forecast outputs into reporting
- Status: DONE (2026-11-29)
- Deliverables: `sql/007_forecast_evaluation.sql`,
  `src/supply_planning/forecasting/{persistence,reporting}.py`, `dashboard/app.py`
- Acceptance criteria:
  - Actuals, forecasts and errors are distinguishable.
  - Dashboard metrics reconcile to saved evaluation results.
  - Limitations are visible.
- Note: verified two ways — the computations directly against the live database (every number
  matches the P2.3/P2.4 notebooks exactly), and the rendered UI confirmed visually by the user.
  Separately, user feedback on the actual-vs-forecast chart ("the model isn't accurate enough")
  led to a decision to extend the demand history to ~4 years — tracked as a new task below.
- Re-run note (P2.6, 2026-12-01): dashboard code updated for the new model/scenario names;
  re-verified by calling the exact functions the page uses against the live database — numbers
  match the refreshed P2.3/P2.4 notebooks exactly. The rendered page itself was **not**
  re-confirmed visually this session (Chrome extension unavailable, same blocker class as
  P1.6) — pending visual confirmation next session, same precedent as the original P2.5 entry.

### P2.6 — Extend demand history to ~4 years and re-validate forecasting
- Status: DONE (2026-12-01) — history generated/ingested and verified byte-identical; P2.1-P2.5
  all re-run and reproduced identically across two independent executions each. One item remains
  only partially verified: the dashboard's rendered page was checked by computation (matches the
  saved tables exactly) but not re-confirmed visually in a browser this session — a Chrome
  extension connectivity gap, not a code or data defect; flagged for visual confirmation next
  session, same pattern already used once for the original P2.5 build.
- Deliverables: new synthetic demand-history weeks prepended before 2026-03-02 (same 120
  products, same `generate_demand` logic, no change to the generator itself), ingested
  additively into `analytics.fct_demand_actual`; P2.1-P2.5 re-run on the richer history.
- Acceptance criteria:
  - The existing 2026-03-02→2026-09-21 demand rows are byte-identical after this change - no
    regression to already-validated P1.5/P1.6/P1.7 numbers.
  - `inventory_snapshot`, `purchase_order_line` and `capacity` are untouched (user-scoped
    decision: demand history only, not a full fixture regeneration).
  - A real annual seasonal period becomes testable (Holt-Winters `seasonal_periods=52`), and
    the P2.3 model comparison (including the user's polynomial-regression question) is re-run,
    whatever the result.
  - Every number this produces is verified against the data, not assumed better just because
    there is more of it.

### P2.7 — Correct stockout-censored demand before model fitting
- Status: DONE (2026-12-01)
- Deliverables: `src/supply_planning/forecasting/censoring.py`
  (`reconstruct_censored_weeks`, `find_censored_weeks_without_comparator`); `evaluate.run_backtest`
  and `scenarios.build_scenario_demand` both corrected (never the oracle scenario, never the
  evaluation target); `tests/test_forecast_censoring.py` (7 tests) plus 1 integration test in
  `tests/test_forecast_scenarios.py`.
- Trigger: user feedback that P2.6's re-run errors were "still huge." Investigation (not
  assumption) found the real driver before writing any code: the `was_stocked_out` segment of the
  P2.6 backtest had R² = −1.34 (worse than predicting the mean) because every model was being fit
  on raw, possibly-understated censored demand - a known gap disclosed since P2.2 but never
  corrected.
- Acceptance criteria:
  - Method confirmed with the user before implementing (median of other, non-censored years at
    the same ISO week, computed only within a fold's own training window - no future information
    can leak into an earlier fold).
  - The disclosed fallback (raw value kept when no comparator exists) is empirically justified,
    not assumed rare: measured at 56 of 5,757 (~1%) censored training-week occurrences across the
    real 8-fold backtest before committing to the design.
  - Oracle (P2.4) and the evaluation target (`actual`, P2.3) are never corrected - only a model's
    training input.
  - Every number re-run after the change is reported, including where it got worse.
- Finding: overall accuracy improved modestly (`holt_winters_52` MAE 2.67→2.59,
  R² 0.84→0.852) and the P2.4 replenishment decision improved dramatically (mean abs. order-qty
  error vs. oracle 0.59→**0.10**, seasonal_naive 0.68→0.17) - but the censored-week *segment itself*
  got measurably **worse** (R² −1.34→−1.48, MAE 6.64→6.89): a model trained to predict true demand
  instead of censored demand now disagrees more, not less, with the still-artificially-low recorded
  actual it is scored against on exactly those weeks. PACK family (R² 0.26→0.27) and the
  negative-R² SKU count (24→25) were essentially unaffected - confirming those were never a
  censoring problem to begin with, see P2.8 and `docs/FORECAST_EXPERIMENT.md` §7.3. Full
  investigation in the 2026-12-01 session log entry.

### P2.8 — Per-product model selection ("champion" per SKU)
- Status: DONE (2026-12-06)
- Trigger: user's follow-up question after P2.7 - given P2.3 already shows per-SKU performance
  varies a lot (25 of 120 products have negative R² even for the best overall model,
  concentrated in PACK and a few erratic SKUs), would choosing a different model per product do
  better than forcing one global model on all 120?
- Design decided with the user before implementing: nested, leave-one-fold-out selection
  (`src/supply_planning/forecasting/champion_selection.py`) - for each of the 8 rolling-origin
  folds, the champion per SKU is chosen using only the other 7 folds, then scored only on the one
  held out from that choice. Candidate pool reduced to `holt_winters_52`, `holt`, `croston`,
  `naive` (not all 7 P2.3-P2.6 models) - a legibility scope cut, not a compute saving, confirmed
  with the user: nothing is refit, this only re-slices the already-persisted
  `analytics.fct_forecast_backtest`.
- Result (`notebooks/p2_8_champion_model_selection.ipynb`; numbers in
  `docs/FORECAST_EXPERIMENT.md` §7): nested selection beats always-`holt_winters_52` by a small,
  real margin, with only 174 of 960 (fold, product) decisions actually switching - 160 of those
  on PACK. On PACK, every one of the 20 SKUs improves over the global model, but **none reach a
  positive R²** either way: model choice helps but is not PACK's root cause, confirming and
  extending P2.7's finding rather than reversing it.
- Tests: `tests/test_champion_selection.py` - 4 tests, including one that proves a model perfect
  *on* the held-out fold itself is never selected for it (the core leakage-safety property).
  Full suite re-run 2026-12-06: 176 passed.

### P2.9 — Publish and explain milestone
- Status: DONE (2026-12-08)
- Scope, agreed with the user: close the Phase 2 milestone **and** make the repository presentable
  to an industrial recruiter before Phase 3 starts — the public GitHub repository was 20 commits
  behind (`origin/main` at `b6790c2`, end of P1.7), so neither Phase 2 nor the P1.6 dashboard was
  visible to anyone opening the link.
- Acceptance criteria:
  - README documents validation design and baseline comparison. **Met** — `README.md` "Results on
    the committed fixture" states the rolling-origin design, the baseline comparison and the
    order-quantity consequence, each linking to `docs/FORECAST_EXPERIMENT.md` §7 rather than
    restating it; the full reasoning moved to `docs/CASE_STUDY.md`.
  - User can explain leakage, the split strategy and the chosen metrics. **Met** — spoken
    checkpoint, done with the user; not a file, so it leaves no artefact in the repository.
  - Reviewer agent has no unresolved blockers. **Met** — the pass was run before merging, not
    after. It returned two blockers, both in the README quickstart: a documented command that
    destroyed the committed 208-week fixture (and a false "byte-for-byte" determinism claim), and a
    stale "expected: exactly 4 data-quality issues" where the real number is 5. Both were verified
    independently (reading both generator scripts and the CSV date range; running
    `scripts/run_ingestion.py` → `Total issues: 5`) and fixed, along with six should-fix findings
    and three observations — the full list is in `docs/SESSION_LOG.md`. No finding was accepted
    without checking it first.
- Delivered in this task:
  - Documentation figures consolidated to one home each (`docs/BUSINESS_RULES.md` §4.5 for the
    Phase 1 KPIs, `docs/FORECAST_EXPERIMENT.md` §7 for every forecast and scenario figure), and two
    real documentation defects fixed on the way: `docs/ARCHITECTURE.md` named a table
    (`analytics.fct_demand_forecast`) that was never built, and the two Phase 2 output tables had
    no field definitions at all — now `docs/DATA_DICTIONARY.md` §9–§10.
  - `README.md` 528 → ~215 lines; `docs/CASE_STUDY.md` (new) holds the per-task narratives.
  - `docs/PROJECT_BRIEF.md` target role reframed to production and supply-chain planning roles,
    with no claim about any sector's systems.
  - `pyproject.toml` (packaging, pytest config, ruff config, `dev` extra), `pytest.ini` deleted,
    `ruff format` applied repo-wide, and every lint finding fixed rather than silenced — including
    five `zip(..., strict=True)` call sites, one of which (`evaluate.run_backtest`) would have
    silently evaluated a short forecast on fewer weeks than it was asked for.
  - `.github/workflows/ci.yml` (ruff + pytest on every push and PR), `docker-compose.yml`
    (postgres:17, `sql/` applied as init scripts, so the demo runs from a clean clone without a
    local PostgreSQL), `LICENSE` (MIT).
  - The `p2.8b-pack-safety-stock-exploration` branch, unmerged across two sessions, merged into
    `main` (`planning/safety_stock.py`, `metrics.residual_std`, `models.mean_forecast`, two
    notebooks, `ASM-08` revised to a flat 95%). `p1.6-power-bi-report` deleted, already merged.
- Checks run: `ruff check .` clean, `ruff format --check .` clean, `python -m pytest` **184
  passed** (176 before the `p2.8b` merge), 0 `DeprecationWarning` (was 2), `pip install -e .`
  followed by an import and a script run with `PYTHONPATH` unset.
- Delivered 2026-12-08 (second session on this task): **the six dashboard screenshots**, the gap
  the first session could not close. Captured by the user (`docs/screenshots/`), then read and
  reconciled one by one against the README's "Results on the committed fixture" table before being
  committed — 1.98 weeks of cover, 117 SKUs short, `FOOT` at ~122 % in the week of 2026-06-15,
  71/215 OTIF lines, `holt_winters_52` MAE 2.59 vs `naive` 5.71, order-quantity error 0.10 vs 2.05.
  Every figure matches; none was taken on a regenerated fixture. New README section
  "The dashboards" places each image next to the figure it demonstrates, which closes the real
  gap recorded on 2026-12-06: a reader who will never install PostgreSQL now sees that the
  pipeline produces something. Two naming defects fixed on the way, both of which would have
  broken only in production: the directory was created as `docs/Screenshots` (capital S — silently
  fine on case-insensitive macOS, a 404 on GitHub and on Linux CI), and one file carried a
  malformed `_part1png.png` suffix.
- Not done, and why: **the `docker-compose.yml` has not been executed** — the Docker daemon was
  not running on this machine, in either session. Its SQL-init assumption was verified statically
  (no `CREATE ROLE`/`GRANT` anywhere in `sql/`, `001`…`007` ordering correct) but the stack has
  never actually been brought up — stated here rather than implied by its presence in the README.

### Candidate task — wire the Phase 2 forecast into the Phase 1 planning run
- Status: TODO (not scheduled; recorded so it stops being buried inside P1.6's narrative)
- Problem: `planning/run.py` reads *future* weeks straight from `analytics.fct_demand_actual`, so
  every number on the Control Tower's Shortage & Coverage tab — weeks of cover, the shortage
  counts, the structural/actionable split — silently assumes perfect knowledge of future demand.
  It is P2.4's `oracle` scenario, unlabelled. Disclosed in the module's own docstring since P1.5.
- Why it was deferred twice: it changes a `DONE` Phase 1 deliverable and risks blurring the
  forecasting/replenishment separation P2.4 deliberately maintains. The same decision also covers
  whether `planning/safety_stock.py`'s measured recommendation replaces the flat `ASM-03`.

## Phase 3 — ERP-to-APS Digital Transformation Simulator (35–55 hours)

### P3.1 — Learn Odoo data and API basics
- Status: TODO
- Acceptance criteria:
  - Odoo version and supported API method are documented.
  - Test instance uses synthetic data.
  - Read-only extraction works before any write operation is considered.

### P3.2 — Map business process
- Status: TODO
- Deliverables: current/future process diagram
- Acceptance criteria:
  - Roles, inputs, decisions, outputs and exceptions are represented.
  - Unclear business rules are listed as open questions.

### P3.3 — Write requirements and user stories
- Status: TODO
- Deliverables: `docs/requirements/`
- Acceptance criteria:
  - Requirements have stable IDs and priorities.
  - User stories include testable acceptance criteria.
  - Non-functional concerns such as data quality and auditability are considered.

### P3.4 — Build traceability matrix and test plan
- Status: TODO
- Acceptance criteria:
  - Each priority requirement links to design elements and test cases.
  - Positive, negative and boundary scenarios are covered.
  - Test data is reproducible.

### P3.5 — Integrate ERP extract with analytical model
- Status: TODO
- Acceptance criteria:
  - Supported API/export is used.
  - Credentials remain outside source control.
  - Pagination, errors and reruns are handled appropriately.
  - Source-of-truth fields are documented.
  - Odoo's internal tables are not directly modified.

### P3.6 — Simulate APS rules and monitor exceptions
- Status: TODO
- Acceptance criteria:
  - Simulation is clearly labelled and its limitations documented.
  - Business rules are configurable and tested.
  - Missing data and infeasible scenarios are visible to the user.

### P3.7 — Publish and explain milestone
- Status: TODO
- Acceptance criteria:
  - A demo follows one requirement from business need to test evidence.
  - User can explain one user story, its acceptance criteria and linked tests.
  - Reviewer agent has no unresolved blockers.

## Phase 4 — Portfolio integration and interview preparation (15–25 hours)

### P4.1 — Consistent end-to-end demo
- Status: TODO
- Acceptance criteria:
  - Shared product/time keys and naming are consistent.
  - Data flow across projects is documented.
  - Demo can be reproduced from a clean setup.

### P4.2 — Final portfolio review
- Status: TODO
- Acceptance criteria:
  - README, screenshots, limitations and data provenance are complete.
  - No secrets or private data are committed.
  - Tests and setup instructions are accurate.

### P4.3 — Interview practice
- Status: TODO
- Acceptance criteria:
  - Prepare a 3-minute project explanation.
  - Answer questions about supply KPIs, SQL joins, forecast validation, ERP integration and user stories.
  - Perform one small code/query change without AI assistance.

## Working rule

Only one major task should be `IN_PROGRESS` at a time. Keep tasks small enough to finish in one or a few focused sessions. If a task exceeds its estimate by 50%, stop and reduce scope before adding complexity.
