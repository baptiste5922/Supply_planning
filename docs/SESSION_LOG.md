# Session Log

Append one entry after each meaningful working session. Keep entries concise and factual.

## Template

### YYYY-MM-DD — Task ID and title
- **Goal:**
- **Implemented:**
- **Concepts learned:**
- **Checks run and actual results:**
- **Known limitations / decisions:**
- **Next task:**
- **Question I can now answer without AI:**

---

### 2026-10-14 — Context bundle created
- **Goal:** Establish project context, roadmap, teaching rules, specialist agents and reusable skills.
- **Implemented:** Initial Claude Code context files and project roadmap.
- **Concepts learned:** Not yet assessed; use the learning-first workflow during implementation.
- **Checks run and actual results:** Bundle creation only; no application code or project tests have been run.
- **Known limitations / decisions:** This is a planning scaffold, not a working application. Confirm local Claude Code support and adapt if the installed version differs.
- **Next task:** P0.1 — Define the fictional business and decisions.
- **Question I can now answer without AI:** What are the three portfolio projects and how do they support the target role?

### 2026-10-19 — P0.1 Business rules and P0.2 Repository and Python environment
- **Goal:** Define the business frame before any implementation, then make the repository
  versioned and reproducible.
- **Implemented:**
  - `docs/BUSINESS_RULES.md`: fictional company Alpiflow (trail running), 4 product families,
    grain SKU x week, 13-week horizon, single warehouse `WH-01`, unit = piece. 6 business
    decisions, 4 KPI definitions (weeks of cover, projected shortage, capacity utilisation,
    supplier OTIF), 10 labelled assumptions `ASM-01..ASM-10`, 6 open questions.
  - `requirements.txt` (pandas, SQLAlchemy, psycopg[binary], python-dotenv, pytest),
    `src/supply_planning/` package with environment-based configuration loading,
    `pytest.ini`, `tests/test_smoke.py`.
  - `.gitignore` fix: the `*.csv` rule was hiding the `data/sample/` fixtures that P1.3 must
    version; added a negation for `data/sample/**`.
  - `README.md`: added a `Getting started` section with the reproducible install procedure.
  - Repository initialised with git (it was not versioned at all before today).
- **Concepts learned:** choice of planning grain (day-of-week noise, intermittent demand),
  projected inventory balance equation, the rescheduled-promise-date pitfall in supplier OTIF,
  why configuration must fail loudly rather than fall back to defaults.
- **Checks run and actual results:**
  - `python -m pytest` -> `5 passed` (run twice: project venv, and a freshly created venv
    built only from the README instructions).
  - `git add --dry-run` confirmed `data/sample/*.csv` is tracked while `data/raw/*.csv` stays
    ignored, and that neither `.env` nor `.venv/` is staged.
  - No database connection was tested; PostgreSQL is not used yet.
- **Known limitations / decisions:** the numeric assumptions (lead times, capacity, safety
  stock, service targets) are synthetic and not validated by a domain expert. Stockout-censored
  sales remain an open question and must be settled before P1.3. Python 3.14 is the only
  interpreter available locally; all wheels installed without compilation.
- **Next task:** P0.3 — document the data flow in `docs/ARCHITECTURE.md`.
- **Question I can now answer without AI:** why plan at SKU x week rather than SKU x day, and
  what the projected inventory balance equation computes.

### 2026-10-20 — P0.3 Learn the data flow
- **Goal:** document, before any schema or code, where each number comes from and which system
  owns it.
- **Implemented:**
  - `docs/ARCHITECTURE.md` rewritten from the generic scaffold into an Alpiflow-specific
    document: Phase 1-2 flow diagram (CSV/generator -> Python extract/validate/transform ->
    PostgreSQL `raw`/`clean`/`analytics` -> Power BI), a separate Phase 3 diagram showing the
    Odoo test instance as an **optional, read-only** operational source, a component
    responsibility table with an explicit "does not do" column, the three-schema layering with
    naming conventions, a **source-of-truth table per data domain** for Phases 1-2 and 3,
    execution/reproducibility conventions, repository layout, and an out-of-scope list.
  - `docs/BUSINESS_RULES.md`: open question "Source of truth per field" closed for Phases 1-2
    and marked "proposed" for Phase 3; header annotated with the amendment.
  - `docs/ROADMAP.md`: P0.3 marked DONE.
- **Concepts learned:** why a one-way data flow is what makes a result reproducible; why `raw`
  must be kept even though it is messy (it separates "wrong at source" from "broken by my code");
  the difference in purpose between `clean` (is this row trustworthy) and `analytics` (is this row
  shaped for a question); the rule "one field, one producer" as the way conflicts are resolved;
  why a labelled assumption is a legitimate source of truth while a hidden default is not.
- **Checks run and actual results:**
  - `python -m pytest` -> `17 passed` (documentation-only change, run to confirm no regression).
  - Acceptance criteria re-read against the file: the three criteria of P0.3 are each covered by
    §1.1, §1.2 and §2 + §4 respectively.
  - No database or Odoo connection was attempted; PostgreSQL is still unused.
- **Known limitations / decisions:** the Phase 3 source-of-truth column is a proposal, not a
  verified decision — it assumes Odoo demo data is credible enough to replace the synthetic
  catalogue, stock and purchase orders, which can only be confirmed in P3.5. The table names
  listed for the `analytics` schema are an intention, not a committed schema; P1.2 may rename or
  drop some. No orchestrator, no container, no write-back to Odoo in v1, by explicit decision.
- **Next task:** P1.1 — define the data grain, data dictionary and field-level rules
  (`docs/DATA_DICTIONARY.md`), which must settle the remaining open questions that block P1.3
  (stockout censoring, returns, end-of-life SKUs).
- **Question I can now answer without AI:** which system owns the on-hand stock figure, which
  system owns the projected shortage, and what to conclude when the two disagree.

### 2026-10-21 — P1.1 Data grain, dictionary and KPI rules
- **Goal:** turn the generic `docs/DATA_DICTIONARY.md` draft into a field-level, typed, keyed
  dictionary that P1.2 can translate directly into `CREATE TABLE` statements, and close the
  remaining open question that explicitly blocked this task.
- **Implemented:**
  - `docs/DATA_DICTIONARY.md` rewritten: seven tables (`dim_product`, `dim_calendar`,
    `dim_supplier`, `fct_demand_actual`, `fct_inventory_snapshot`, `fct_purchase_order_line`,
    `fct_capacity`), each with grain stated in one sentence, PK/FK, types, units, and an explicit
    missing-data rule. `fct_demand_forecast` and `fct_planning_exception` deliberately left
    undefined — they are Phase 2 / P1.5 outputs, not source tables, and defining them now would
    mean guessing their shape.
  - `docs/BUSINESS_RULES.md`: closed the "e-commerce returns" open question (ignored in v1,
    documented as a limitation on `fct_demand_actual`); added `ASM-11` (capacity split by family)
    to resolve a gap found while writing the capacity table — `ASM-05` only gave one warehouse-wide
    total, but the KPI in §4.3 is defined at family grain.
  - `docs/ROADMAP.md`: P1.1 marked DONE.
- **Concepts learned:** grain can legitimately differ between the `clean` and `analytics` layers
  (channel-level vs SKU-week aggregated) as long as it is documented; `NULL` vs `0` vs an absent
  row are three distinct, meaningful states (`received_qty`, missing SKU-weeks); why lead time and
  MOQ live in configuration keyed by family rather than on the supplier dimension (one source of
  truth per fact); why the two purchase-order cancellation reasons must stay distinct values
  rather than collapsing into one `cancelled` status, because the OTIF KPI treats them differently.
- **Checks run and actual results:** `python -m pytest` → `17 passed` (documentation-only change,
  run to confirm no regression). No database exists yet to check the dictionary against.
- **Known limitations / decisions:** `ASM-11`'s family split (35/25/25/15%) is an invented,
  labelled, configurable percentage, not a measured warehouse capability — it will over-report
  family-level capacity overload compared with a warehouse that can reallocate pickers across
  families within a week. Returns, stockout censoring, promotions and collection end-of-life
  remain open and are deferred to the tasks that explicitly depend on them (P1.2, P1.3, P2.3).
- **Next task:** P1.2 — design the PostgreSQL schema (`sql/`) directly from this dictionary:
  primary/foreign keys, `CHECK` constraints on `family` and `status`, and confirmation that the
  schema can be created on a fresh development database.
- **Question I can now answer without AI:** why `fct_purchase_order_line.promised_receipt_date`
  must be immutable once a purchase order is confirmed, and why `cancelled_by_alpiflow` and
  `cancelled_by_supplier` cannot be merged into a single `cancelled` status.

### 2026-10-29 — P1.2 PostgreSQL schema
- **Goal:** translate `docs/DATA_DICTIONARY.md` directly into versioned SQL DDL for the three
  schemas, and prove — not just assert — that it creates cleanly and that its constraints work.
- **Implemented:**
  - `sql/001_create_schemas.sql`, `sql/002_raw_tables.sql`, `sql/003_clean_tables.sql`,
    `sql/004_analytics_tables.sql`: `raw` (7 loose-typed tables + ingestion metadata, no PK on
    business keys — append-only), `clean` (7 typed/keyed tables, plain names, PK/FK/CHECK exactly
    per the dictionary), `analytics` (same 7 tables, `dim_`/`fct_` prefixes). Decision: `clean` and
    `analytics` share the same shape for v1 — no transformation exists yet to justify a
    difference; the schema boundary is there so one can later diverge without touching the other.
  - `README.md`: added the dev-database setup step (createuser/createdb/`psql -f sql/*.sql`) and
    corrected a stale test count (`5 passed` → `17 passed`, left over from P0.1).
- **Concepts learned:** why a weekly fact's `week_start_date` can `REFERENCES calendar(calendar_date)`
  directly — the Monday of every week is itself a row in the daily calendar table, so no separate
  "weeks" table is needed; why some documented rules (`unit_of_measure`'s constancy, `site_id`'s
  single current value, `promised_receipt_date`'s immutability) are deliberately **not** encoded as
  `CHECK` constraints — a `CHECK` would force a schema migration exactly when the documented
  future extension (multi-unit, multi-site) happens, which defeats the column's stated purpose;
  why `raw` has no uniqueness on business keys (append-only, dedup happens on the way to `clean`).
- **Checks run and actual results:**
  - Started an isolated Homebrew PostgreSQL 18 on port 5433 (the machine already runs a system
    PostgreSQL on 5432 for other work, managed by pgAdmin — left untouched on purpose).
  - `createuser supply_planning_app` (no superuser/createdb attributes) + `createdb
    supply_planning_lab`; ran the four SQL files in order with `psql -v ON_ERROR_STOP=1` →
    21/21 `CREATE TABLE`/`CREATE SCHEMA` statements succeeded, 0 errors.
  - Re-ran the same four files against the already-created schema → all `NOTICE: ... already
    exists, skipping`, 0 errors (idempotency check).
  - Inserted valid rows into `clean.product`/`clean.calendar`/`clean.demand_actual`, then
    deliberately tried three invalid inserts: a `FOOT` product with no `size` (rejected by
    `product_size_matches_family`), an unknown `family` value (rejected by the `family` `CHECK`),
    and a `demand_actual` row pointing at a non-existent `product_id` (rejected by the foreign
    key) — all three failed exactly as designed.
  - Dropped and recreated `supply_planning_lab` from scratch, re-ran the four files once more →
    clean database, 7 tables in each of `raw`/`clean`/`analytics`, 0 errors. This is the state the
    database is left in.
  - `python -m pytest` → `17 passed` (no application code changed; regression check only).
- **Known limitations / decisions:** `clean` and `analytics` are currently identical in shape —
  acceptable for v1 per `docs/ARCHITECTURE.md` ("no layer added just to look sophisticated"), but
  P1.4/P1.5 may reveal a real transformation that belongs only in `analytics`. `raw` table shapes
  are a forecast of what P1.3's generator will produce, typed loosely in TEXT; if the generator's
  actual columns differ, `sql/002_raw_tables.sql` will need a follow-up migration file, not an edit
  to this one. The local `.env` points at a project-only PostgreSQL instance on port 5433,
  deliberately separate from the pre-existing system PostgreSQL on this machine.
- **Next task:** P1.3 — build the deterministic synthetic dataset (generator + `data/sample/`
  fixtures), which will also settle the still-open stockout-censoring question before anything is
  generated.
- **Question I can now answer without AI:** why `clean.calendar` doesn't need a separate "weeks"
  table for a weekly fact to reference, and why three of the dictionary's documented rules are
  deliberately left unenforced by a `CHECK` constraint.

### 2026-11-01 — P1.3 Synthetic dataset generator
- **Goal:** build a deterministic, seeded generator for all seven P1.3 tables, settle the
  still-open "stockout-censored sales" question first, and produce a small committed fixture
  under `data/sample/` with documented edge cases for P1.4/P1.5 to test against.
- **Implemented:**
  - Decision (user-confirmed): `was_stocked_out` is added to `fct_demand_actual`. Closed in
    `docs/BUSINESS_RULES.md` §6 and `docs/DATA_DICTIONARY.md` §4.
  - `sql/005_add_stockout_flag.sql`: a follow-up migration (not an edit to `002`/`003`/`004`, per
    the decision already recorded when those files were written) adding the column to
    `raw`/`clean`/`analytics`, `NOT NULL` with the `DEFAULT` dropped immediately after the `ALTER`.
  - `src/supply_planning/generator/`: `assumptions.py` (typed `ASM-03/04/05/06/07/09/11` register,
    validated at construction — e.g. `capacity_share` must sum to 1.0), `calendar.py`, `product.py`,
    `supplier.py`, `demand.py`, `inventory.py`, `purchase_order.py`, `capacity.py`, `run.py`
    (orchestrator + raw-shaped CSV writer).
  - `scripts/generate_sample_data.py`: CLI with a `sample` preset (small, fixed window, committed)
    and a `full` preset (realistic ~120-SKU/3-year volume, gitignored under `data/raw/synthetic/`).
  - `data/sample/*.csv` (120 products, 6 suppliers, 30 weeks of demand/inventory/capacity, 240
    purchase-order lines) + `data/sample/README.md` documenting five deliberate edge cases by exact
    key (missing SKU-week, a genuine zero-demand run, negative available stock, a missing promised
    receipt date, one overloaded family-week) and the full OTIF/status rotation in purchase orders.
  - `tests/test_generator.py` (26 tests): determinism per table and end-to-end, every documented
    edge case asserted by exact key, grain/shape invariants (FOOT has `size`, others don't; qty
    fields never negative).
  - `README.md`: step 5 expected count corrected (`17` → `43` passed); added an optional step 6 to
    regenerate the sample dataset.
- **Concepts learned:** why a pure function of `(seed, start_date, end_date, assumptions)` — no
  hidden `date.today()` inside — is what "reproducible" actually requires, and why the committed
  fixture therefore uses a *frozen* window rather than a wall-clock-relative one; why a malformed
  source value (`promised_receipt_date = None`) can only be represented in `raw` and not in `clean`,
  because `clean`'s `NOT NULL` constraint would reject it — the generator models that by typing the
  field `date | None` only at the raw-shaped dataclass level; why a fixed, index-based case rotation
  (not pure randomness) is what actually *guarantees* every status/OTIF outcome appears, rather than
  hoping a random draw hits all six eventually.
- **Checks run and actual results:**
  - `python -m pytest` → `43 passed` (26 new generator tests + 17 pre-existing smoke tests).
  - Ran `scripts/generate_sample_data.py --preset sample` twice to a scratch directory and diffed
    every output file against the committed `data/sample/*.csv`, excluding the `extracted_at`/
    `load_id` metadata columns → byte-identical on all seven files, confirming reproducibility
    directly rather than only through the determinism unit tests.
  - Applied `sql/005_add_stockout_flag.sql` against the dev database (`supply_planning_lab`, port
    5433, left running from P1.2) after the four `sql/00[1-4]*.sql` files → 0 errors; re-ran it a
    second time → `NOTICE: ... already exists, skipping` on every statement, 0 errors (idempotency
    check). `\d` confirms `was_stocked_out boolean not null`, no default, on `clean.demand_actual`
    and `analytics.fct_demand_actual`, and `was_stocked_out text` (nullable) on `raw.demand_actual`.
- **Known limitations / decisions:** demand and inventory are generated independently per
  product-week (scaled by family magnitude/safety-stock assumptions), not by simulating the
  demand → receipt → stock recurrence end-to-end — P1.5 validates that recurrence by hand on its
  own small example instead. Purchase-order volume is a fixed 2 lines/SKU, not a time-phased
  reorder simulation — a deliberate scope cut for a "small sample fixture", not a production-volume
  ordering model. The exact seasonal ISO-week ranges implementing `ASM-09`'s qualitative description
  are this generator's own interpretation, disclosed in `assumptions.py`'s comments, not a new
  registered assumption.
- **Next task:** P1.4 — implement ingestion and quality checks (`src/`) against `data/sample/`:
  logged row counts, invalid-record reporting (not silent dropping), duplicate/missing-key checks,
  and at least one automated test covering a failure case. The five documented edge cases above are
  exactly what those checks must catch.
- **Question I can now answer without AI:** why `promised_receipt_date` can be `NULL` in `raw` but
  never in `clean`, and why the fixture's date window is hard-coded rather than computed from
  "today".

### 2026-11-01 — P1.4 Ingestion and quality checks
- **Goal:** build the `raw -> clean -> analytics` ingestion pipeline (docs/ARCHITECTURE.md §1) for
  all seven tables, implementing each table's missing-data rule from `docs/DATA_DICTIONARY.md`
  exactly, and verify it against the five edge cases P1.3 deliberately built into `data/sample/`.
- **Implemented:**
  - `src/supply_planning/ingestion/quality.py`: `QualityIssue`/`QualityReport`, formalising three
    distinct outcomes a row can have - `REJECTED` (excluded from `clean`), `FLAGGED` (loaded *and*
    reported - a valid but noteworthy fact), `MISSING` (no row to reject; the absence itself is the
    defect, found by comparing loaded keys against the batch's own expected grid).
  - `validators.py`: small parsers (`parse_int`, `parse_date`, `parse_bool`, ...) that return
    `(value, error)` instead of raising, so a bad row is reported, never an unhandled exception.
  - `raw_loader.py` (CSV -> `raw`, append-only, stamps *this run's* `source_system`/`extracted_at`/
    `load_id` rather than trusting the file's own metadata columns), `db_writer.py` (generic
    `INSERT ... ON CONFLICT DO UPDATE` upsert, shared by `clean` and `analytics`), one module per
    table (`product.py` ... `capacity.py`) encoding each table's own rules, `analytics_loader.py`
    (straight `clean -> analytics` copy, same shape in v1), `run.py` (orchestrator: dimensions
    first, then facts, using the dimensions' own just-validated rows as the foreign-key lookup
    sets - no extra round trip to re-read what was just written).
  - `scripts/run_ingestion.py`: CLI, logs row counts per table and every quality issue.
  - **Bug fix (found while verifying against the real database, not part of the original plan):**
    `config.py`'s `sqlalchemy_url()` built an invalid URL for a Unix-socket `PGHOST` (`/tmp`) - a
    URL host component cannot contain `/`. P1.2 never hit this because it only ever connected via
    the `psql` CLI (`-h /tmp`); P1.4 is the first Python code to open a real connection. Fixed by
    moving the socket path to a `host=` query parameter per libpq/psycopg convention, with a new
    test (`test_sqlalchemy_url_handles_a_unix_socket_host`).
  - `tests/test_ingestion.py` (44 tests): every documented edge case asserted by exact reason code
    and key, plus the explicit "a true zero must never be flagged" case.
  - `README.md`, `docs/ROADMAP.md` (P1.4 → DONE).
- **Concepts learned:** why "invalid" is not one concept - a row can be too broken to use
  (`REJECTED`), valid but alarming (`FLAGGED`, loaded anyway), or simply absent (`MISSING`, nothing
  to reject); why a missing `promised_receipt_date` is rejected regardless of `status`, even though
  `docs/DATA_DICTIONARY.md` discusses it in terms of three specific statuses - the schema's
  `NOT NULL` constraint has no such exception, so ingestion's "is this loadable" question is
  stricter than P1.5's later "which calculation excludes it" question; why `raw`'s own extract step
  must re-stamp ingestion metadata rather than trust a source file that happens to already have
  similarly-named columns.
- **Checks run and actual results:**
  - `python -m pytest` → `88 passed` (44 new ingestion tests + 26 generator + 18 smoke, one of
    which is new).
  - Ran `scripts/run_ingestion.py` against `data/sample/` on the dev database (`supply_planning_lab`,
    port 5433) after truncating every table → logged exactly 4 issues, matching
    `data/sample/README.md` by exact key: `missing_sku_week` (`APPAREL-001`/`2026-09-21`),
    `negative_available_stock` (`APPAREL-003`/`2026-03-02`), one rejected `purchase_order_line`
    (`PO-00001`, missing `promised_receipt_date`), `capacity_overload` (`FOOT`/`2026-06-15`). The
    zero-demand run (`APPAREL-002`) produced zero issues, confirmed by query.
  - Row counts after that run: `clean.product`/`analytics.dim_product` = 120, `clean.demand_actual`/
    `analytics.fct_demand_actual` = 3599 (3600 − 1 missing), `clean.purchase_order_line` = 239
    (240 − 1 rejected) - `clean` and `analytics` match exactly on every table, as expected from a
    straight copy.
  - Idempotency: re-ran the same ingestion a second time without truncating → `raw.product`
    120 → 240 and `raw.demand_actual` 3599 → 7198 (append, as designed), while `clean`/`analytics`
    row counts and content were unchanged (upsert, no duplicates). Then truncated and ran once more
    to leave the database in a single, clean load.
- **Known limitations / decisions:** `analytics` is populated as a plain copy of `clean` with no
  additional transformation, per the P1.2 decision that the two schemas share a shape in v1 - P1.5
  is where a real transformation (if any) would first appear. Duplicate keys within one batch are
  rejected *in full* (both/all copies), never resolved by picking a "first" row - consistent with
  "report, never guess", but means a genuine duplicate costs two good-looking rows, not one.
- **Next task:** P1.5 — calculate planning KPIs and exceptions (coverage, projected shortage,
  capacity utilisation, OTIF) from `analytics`, validated against a small hand-calculated example.
- **Question I can now answer without AI:** why a missing `promised_receipt_date` is rejected for
  every `status`, not just the three `docs/DATA_DICTIONARY.md` discusses, and why `raw` growing on
  every ingestion run while `clean`/`analytics` stay the same size is the idempotency property
  working correctly, not a bug.

### 2026-11-06 — P1.5 Planning KPIs and exceptions
- **Goal:** implement the projected-inventory recurrence (`docs/BUSINESS_RULES.md` §4, "the core
  calculation of the project"), weeks of cover, and replenishment suggestions, validated against a
  hand-calculated 3-week example (mandatory acceptance criterion) and against the real `data/sample/`
  fixture through the full `raw -> clean -> analytics` pipeline built in P1.3/P1.4.
- **Implemented:**
  - Refactor (prerequisite): moved `assumptions.py` and `quality.py` out of `generator/`/
    `ingestion/` into `src/supply_planning/` directly, so `planning/` (new) and the two existing
    packages share one copy of each instead of planning reaching into generator's package.
  - `src/supply_planning/planning/`: `projected_inventory.py` (the `PI_t` recurrence;
    `MissingDemandDataError` instead of defaulting a missing week to zero), `coverage.py`
    (`weeks_of_cover`, capped at 13 with `no_forward_demand` on zero cumulative demand, never
    infinite/`None`), `replenishment.py` (suggests an order qty/date from MOQ and lead time;
    `MissingLeadTimeError` instead of defaulting a missing family), `run.py` (orchestrator: reads
    `analytics` via SQLAlchemy, computes per product, writes `analytics.fct_projected_inventory`).
  - `sql/006_planning_outputs.sql`: `analytics.fct_projected_inventory` (grain
    `planning_origin_date` × `product_id` × `week_start_date` — the origin is part of the key so
    two runs on two Mondays coexist) plus two views, `v_capacity_utilisation` and `v_supplier_otif`,
    computed directly from `fct_capacity`/`fct_purchase_order_line` with no new input data.
  - **Design decision, not in the original plan but needed once `fct_planning_exception` (the
    placeholder name in `docs/ARCHITECTURE.md`/`docs/DATA_DICTIONARY.md`) had to become a real
    table:** implemented as `fct_projected_inventory` holding every week (not only exceptions) plus
    the two views — an exception is a `WHERE` filter on existing numbers, never a second stored
    copy. Both docs updated to point at the real shape.
  - `scripts/run_planning.py`: CLI, default planning origin `2026-05-04` (a Monday inside
    `data/sample/`'s fixed window chosen so the 13-week horizon and the 8-week trailing-average
    window both stay inside the fixture's known dates).
  - `tests/test_planning.py` (12 tests): the mandatory hand-calculated example (`OH=100, SS=30`,
    3 weeks, verified line by line in the test's own comments, including the `PI == SS` boundary
    which is *not* a shortage), zero-demand coverage, missing-lead-time, and one infeasible-plan
    scenario (`docs/.claude/skills/supply-planning`'s "test at least one scenario with no feasible
    plan").
  - `README.md`, `docs/ROADMAP.md` (P1.5 → DONE), `docs/ARCHITECTURE.md` §3, `docs/DATA_DICTIONARY.md`
    (new §8, renumbered §9/§10).
- **Concepts learned:** why the planning origin has to be part of the output table's primary key
  (a re-run on a different Monday is a new fact, not a correction of the old one); why `PI == SS`
  must not count as a shortage (`shortage = max(0, SS - PI)` is exactly 0 there, and
  `first_shortage_week` uses that, not a separate `<=` check) - got this slightly wrong on a first
  mental pass and the hand example caught it; why "missing lead time" (`docs/BUSINESS_RULES.md`
  §4.2) only ever shows up as a *tested* defensive branch, not a real occurrence against this
  fixture - `Assumptions.lead_time_weeks` is validated complete for all four families at
  construction, so the real pipeline can never actually trigger it.
- **Checks run and actual results:**
  - `python -m pytest` → `100 passed` (12 new planning tests + 88 from P1.3/P1.4, including the
    refactor's import-path updates).
  - Applied `sql/006_planning_outputs.sql` to the dev database twice → `CREATE TABLE`/`CREATE VIEW`
    then `NOTICE: ... already exists, skipping`, 0 errors (idempotency check).
  - Ran `scripts/run_planning.py` (origin `2026-05-04`) against the already-ingested `data/sample/`
    data: `1680` rows written (`120` products × `14` rows), confirmed idempotent on a second run
    (same count, no growth - the table's primary key makes the upsert a true no-op on identical
    input). Spot-checked one SKU's full 14-row output by hand against the query result: every
    `PI_t` matched `previous_pi + receipts - demand` exactly.
  - Queried `analytics.v_capacity_utilisation`/`v_supplier_otif` directly: correctly surfaced the
    P1.3 `FOOT`/`2026-06-15` overload at `122.3%`, and an overall ~33% OTIF rate consistent with the
    generator's documented 3-success-out-of-10 status rotation (`data/sample/README.md`).
  - Of 120 products, 117 showed a projected shortage within the horizon and only 3 had a feasible
    replenishment suggestion - confirmed this is the already-documented P1.3 limitation showing
    through (demand and inventory are generated independently, not as a consistent simulation), not
    a P1.5 defect, by hand-verifying one SKU's numbers were internally arithmetically correct.
- **Known limitations / decisions:** demand for weeks "in the future" relative to the planning
  origin is read from `analytics.fct_demand_actual` (real synthetic actuals), not a forecast - a
  disclosed Phase-1 stand-in, replaced once Phase 2 exists. `safety_stock_units` is sized from the
  mean of the 8 weeks immediately before the origin - a generator-level interpretation of `ASM-03`'s
  "weeks of average demand" text, not a new registered assumption (disclosed in `planning/run.py`'s
  docstring, same pattern as P1.3's seasonality windows). Replenishment suggestions are not written
  anywhere (no `propose_purchase_order` output table) - P1.5's acceptance criteria only require the
  logic and its tests, not a persisted suggestion log.
- **Next task:** P1.6 — build the Power BI report on top of `analytics` (including
  `fct_projected_inventory` and the two new views), with product/time filtering and KPI definitions
  visible on the report itself.
- **Question I can now answer without AI:** why a projected inventory exactly equal to the safety
  stock is a warning boundary, not yet a shortage, and why 117 out of 120 SKUs showing an
  "infeasible" replenishment suggestion in this fixture is a known data-generation limitation, not
  a bug in the recurrence itself.

### 2026-11-17 — P1.6 Power BI report (specification + SQL validation, build still open)
- **Goal:** finish as much of P1.6 as is verifiable without Power BI Desktop itself, since it
  requires Windows and no Windows VM is available on this Mac right now; decided with the user to
  keep the documentation/validation work moving and leave an exact checklist for a Windows PC
  session later, rather than claiming the report is built when it is not.
- **Implemented:**
  - `docs/POWER_BI_REPORT.md` §3: page specification for the three report pages ("Shortage &
    Coverage", "Capacity", "Supplier Delivery (OTIF)"), each mapped to specific decisions from
    `docs/BUSINESS_RULES.md` §2, with the shared layout rules (synthetic-data banner, family/SKU
    slicers, `planning_origin_date` slicer where relevant) and the KPI-card label text copied
    verbatim from `docs/BUSINESS_RULES.md` §4 rather than reworded.
  - `docs/POWER_BI_REPORT.md` §4: a 10-step build checklist to run once Power BI Desktop is
    available, ending in updating §3.4's reconciliation table and only then setting P1.6 to DONE.
  - `docs/ROADMAP.md`: P1.6 moved `TODO` → `IN_PROGRESS` with the blocker stated explicitly.
- **Concepts learned:** Decision 6 ("coverage per family aligned with the defined service target")
  cannot actually be answered quantitatively by this report — `ASM-08` (the 95%/98% service-level
  target) is a registered assumption in `docs/BUSINESS_RULES.md` that no code anywhere converts
  into a stored number; grepping `src/` and `sql/` for `service_level`/`ASM-08` returns nothing.
  The honest move is to disclose that gap on the report page, not to invent a weeks-of-cover
  threshold that looks like it comes from `ASM-08` but doesn't.
- **Checks run and actual results:** ran the four §2 validation queries directly against the local
  dev database (`supply_planning_lab`, port 5433) with `psql`:
  - Weeks of Cover, origin `2026-05-04`, `weeks_ahead = 0`: 120 rows, average `1.98`, `0` rows with
    `no_forward_demand` — a new number, not previously stated in any session log.
  - SKUs with a projected shortage: `117` — matches the P1.5 session log's "117 of 120" exactly.
  - Capacity utilisation, `FOOT`/`2026-06-15`: `122.3%` — exact match to the P1.5 session log.
  - Supplier OTIF overall: `71 / 215 = 33.0%` — matches "roughly 33% overall".
  This confirms the SQL formulas in §2 are correct and stable; it does **not** confirm the DAX
  measures return the same numbers, since no `.pbix` exists yet to check.
- **Known limitations / decisions:** the `.pbix` file, the screenshots, and the DAX-vs-SQL
  reconciliation required by P1.6's acceptance criteria do not exist. Power BI Desktop is
  Windows-only; this Mac has no Windows VM and the user chose not to pay for Parallels to get one.
  Work will resume on a Windows PC using `docs/POWER_BI_REPORT.md` §4 as the exact script.
- **Next task:** execute `docs/POWER_BI_REPORT.md` §4 on a Windows PC: import the model, type the
  9 DAX measures, build the 3 pages, reconcile each measure against the SQL results already
  recorded in §3.4, screenshot every page, then set P1.6 to DONE.
- **Question I can now answer without AI:** why "coverage aligned with a service target" (Decision
  6) is only partly answerable today — the weeks-of-cover number exists, but the numeric service
  target it would need to be compared against (`ASM-08`) was registered as an assumption and never
  actually wired into any calculation or table.

### 2026-11-22 — P1.6 Power BI Service path tried and blocked; task paused
- **Goal:** since Power BI Desktop still requires Windows, try the alternative suggested by the
  user — build the report via Power BI Service (`app.powerbi.com`) in a browser instead, using
  static CSV exports in place of a live connection (the Service can't reach `localhost:5433`
  directly, and the on-premises data gateway that would allow it is itself Windows-only software).
- **Implemented:**
  - Exported the 8 `analytics` tables to CSV via `\copy ... WITH (FORMAT csv, HEADER true)` against
    the local dev database (`supply_planning_lab`, port 5433). Row counts matched the P1.4/P1.5
    session log exactly: 120 products, 210 calendar rows (actually 210, not 211 — header line
    counted separately), 6 suppliers, 3599 demand rows, 3600 inventory-snapshot rows, 239
    purchase-order lines, 120 capacity rows, 1680 projected-inventory rows.
  - Attempted sign-in at `app.powerbi.com` via Chrome browser automation.
  - `docs/POWER_BI_REPORT.md` §4 restructured into §4.1 (what was tried and why it's blocked) and
    §4.2 (the build checklist, now conditional on either blocker being resolved).
  - `docs/ROADMAP.md`: P1.6 status changed `IN_PROGRESS` → `BLOCKED`, both blockers stated.
- **Concepts learned:** Power BI Service sign-in requires a work/school Microsoft 365 tenant, not a
  personal email — this is rejected at the sign-in screen itself, before any question of data
  connectivity is even reached. Creating a trial tenant from a personal email is offered by
  Microsoft, but that is account creation, which stays the user's action, never the assistant's,
  regardless of what the task needs.
- **Checks run and actual results:** `\copy` export of all 8 tables succeeded, 0 errors, row counts
  verified by `wc -l` against the known fixture size. No Power BI Service workspace, dataset, or
  report was created — sign-in itself failed (personal email rejected), so the file-upload /
  modeling-capability question this attempt was meant to answer (what a Free-tier account can and
  cannot do without Desktop) remains unanswered.
- **Known limitations / decisions:** the CSV exports are harmless to keep (synthetic `analytics`
  data only, no secrets) but currently only live in the session's scratch directory, not committed
  — nothing in the roadmap requires committing them, and committing a derived export alongside the
  generator that can reproduce it on demand would be redundant. P1.6 is paused, not abandoned — both
  blockers (no Windows, no work/school Microsoft account) are environmental, not design problems.
- **Next task:** user decision pending on where to resume active work while P1.6 stays paused.
- **Question I can now answer without AI:** why a cloud-hosted BI service still can't be assumed to
  reach a database running on `localhost`, and why "the task needs an account" is never sufficient
  justification for an assistant to create one.

### 2026-11-22 — P1.7 Publish and explain Phase 1 milestone
- **Goal:** make the repository explainable to a recruiter without them reading the code: a README
  that matches reality (the previous one still read like the initial scaffold), and a live check
  that the developer can actually explain the data model, one SQL query and three KPIs — P1.7's
  literal acceptance criteria.
- **Implemented:**
  - `README.md` rewritten in English: project pitch, approach (layered data, labelled assumptions,
    hand-checked calculations), the four implemented KPIs with their formulas and source files, the
    four verified result numbers from the sample dataset, setup/demo steps (kept from the previous
    version, re-verified), an accurate repository-structure tree, and an explicit Known Limitations
    section (P1.6 blocked, the 117/120 shortage artifact, `ASM-08` not wired, no currency, Phase 2/3
    not started).
  - Verified the README's one quantitative claim that needed re-checking: `python -m pytest` →
    `100 passed` (632s), matching the number stated in the README exactly.
  - Learning checkpoint (oral, not written): asked the developer to explain clean-vs-analytics, one
    SQL view, and three of the four KPIs without reading the docs. Two corrections were needed —
    weeks of cover was described as including incoming receipts (it deliberately excludes them,
    `docs/BUSINESS_RULES.md` §4.1/`docs/POWER_BI_REPORT.md` §2.1); projected shortage was described
    as a date (it is a quantity in units — `first_shortage_week` is the separate, derived date). The
    rest (clean/analytics boundary, `v_capacity_utilisation`'s purpose, capacity utilisation itself)
    was correct in substance, with one terminology slip (% utilised vs. % remaining).
  - Ran the `reviewer` agent (read-only) against the branch. Verdict: no blockers. One "important"
    finding: `docs/fiche_technique.md` was untracked, un-ignored, and undecided — resolved by adding
    it to `.gitignore` (developer's choice: personal revision notes, never committed). Two minor
    suggestions acted on: moved the PGPORT-conflict warning in `README.md` from after step 8 to
    right before step 4 (before a reader would actually hit the conflict), and added the same warning
    as a comment in `.env.example` next to `PGPORT`.
  - `docs/ROADMAP.md`: P1.7 → DONE.
- **Concepts learned:** why "the tests pass" and "the acceptance criteria are met" are different
  claims — the reviewer agent was asked explicitly whether any P1.1–P1.5 criterion looked unmet
  despite 100 passing tests, not just whether the suite was green; why an undecided stray file (not
  gitignored, not committed, not deleted) is itself a reviewable risk — the risk isn't the file's
  content, it's that a future broad `git add` has no documented decision to follow.
- **Checks run and actual results:** `python -m pytest` → `100 passed` (sole check needed; no new
  application code was changed, only documentation and `.gitignore`). `git check-ignore` confirmed
  no prior rule covered `docs/fiche_technique.md` before the fix; not re-verified after, since the
  new rule is a straightforward exact-path match.
- **Known limitations / decisions:** the reviewer's three open questions (why a missing demand week
  raises but a missing receipt week defaults to zero; why `v_supplier_otif` treats the two
  cancellation reasons asymmetrically; how to prove the 117/120 shortage number is a data-generation
  artifact rather than an off-by-one) are good interview-prep material but were not written up as a
  separate document — the answers already exist in `docs/SESSION_LOG.md`'s P1.4/P1.5 entries and in
  code comments, and duplicating them was judged unnecessary.
- **Next task:** P1.6 stays `BLOCKED`, resumable once either a Windows machine or a work/school
  Microsoft account becomes available (`docs/POWER_BI_REPORT.md` §4.1). Phase 1 is otherwise
  publishable. Next active task is Phase 2 (`P2.1`, demand dataset and EDA) unless the developer
  chooses to revisit P1.6 first.
- **Question I can now answer without AI:** why weeks of cover and the projected-inventory
  recurrence answer two different questions despite both reading the same inventory position, and
  why a projected shortage is a quantity rather than a date.

### 2026-11-25 — P2.1 Weekly demand EDA

- **Goal:** before any forecasting model is built in Phase 2, check whether
  `analytics.fct_demand_actual` is trustworthy enough to learn from — duplicates, missing
  SKU-weeks, zero-demand runs, stockout censoring and outliers — and close the one remaining open
  business question P2.1 explicitly depends on (`docs/BUSINESS_RULES.md` §6, "Collection
  end-of-life").
- **Implemented:**
  - **Business decision (user-confirmed before coding):** collection end-of-life is **not
    modelled in v1** — the P1.3 generator gives every SKU a full 30-week history, so there is no
    real launch/discontinuation case in this fixture to design a coverage rule against.
    `docs/BUSINESS_RULES.md` §6 and `docs/DATA_DICTIONARY.md` §1 updated to close the question
    with that reasoning.
  - `src/supply_planning/eda/demand.py`: `load_weekly_demand` (reads the existing
    `product_id x week_start_date` grain, no new aggregation), `find_duplicate_sku_weeks`,
    `find_missing_sku_weeks` (recomputes `missing_sku_week` from `analytics` directly, since
    ingestion's `QualityReport` that already finds this is never persisted), `find_zero_demand_runs`,
    `summarize_stockout_censoring`, `find_outliers_iqr` (per-product Tukey's rule, with its
    zero-width/sparse-demand failure mode disclosed in the docstring rather than patched around).
  - `tests/test_demand_eda.py` (9 tests): one hand-built case per function, including the IQR
    method's known sparse-data failure mode as an explicit, asserted case — not just a comment.
  - `requirements.txt`: added `matplotlib`, `ipykernel`, `nbconvert` (not the full `notebook` web
    app — nothing in the roadmap needs the browser UI, only the ability to write and execute one).
  - `notebooks/p2_1_demand_eda.ipynb`: loads the real sample data, runs every check above, plots
    total and per-family weekly demand, and ends with a summary cell that only prints already-
    computed variables (never restates a number by hand, so it cannot drift out of sync on a
    re-run).
  - `README.md`: new "Phase 2" section with the findings below, a step 9 to reproduce the notebook
    headlessly, repository-structure tree and known-limitations updates, test count corrected
    (`100` → `109`).
- **Concepts learned:** why a week-count difference between products is not automatically a
  lifecycle signal — the first execution of the notebook showed `APPAREL-001` with 29 weeks
  against 119 products with 30, which looked exactly like a real launch/end-of-life case, until
  reconciling it against the already-known `missing_sku_week` defect (section 2's own output)
  showed it was fully explained by that one data-quality defect, not a lifecycle effect. Caught by
  actually executing the notebook and reading its real output, not by assuming the check was
  correct; the notebook's section 6 now performs that reconciliation explicitly instead of reading
  a raw count difference at face value. Also: why IQR (not a z-score) is the right default for a
  non-negative, zero-heavy series, and why that method's own failure mode (collapsing to a
  zero-width band on sparse series) is worth asserting as a test case, not just mentioning in a
  docstring.
- **Checks run and actual results:**
  - `python -m pytest tests/test_demand_eda.py` → `9 passed`; full suite `python -m pytest` →
    `109 passed` (100 pre-existing + 9 new), no regressions.
  - `jupyter nbconvert --to notebook --execute` run twice independently on the corrected notebook;
    diffed every code cell's text output (stream/execute_result/error) between the two runs →
    byte-identical, confirming the reproducibility acceptance criterion directly rather than only
    trusting the computation is deterministic.
  - Real findings from the executed notebook, cross-checked against the known sample-data facts
    from the P1.3/P1.4 session log entries: 0 duplicate SKU-weeks; exactly 1 missing SKU-week
    (`APPAREL-001`, 2026-09-21 — the documented P1.3 edge case); exactly 1 zero-demand run of ≥3
    weeks (`APPAREL-002`, 2026-03-02 to 2026-03-16, `any_stocked_out = False` — the documented
    genuine-zero edge case, not censored); 4.2% of SKU-weeks flagged `was_stocked_out` overall; 26
    SKU-weeks (0.7%) flagged by the IQR check, 0 of them from its zero-width failure mode.
  - Database state reused from P1.4/P1.5, re-verified before trusting it: `analytics.fct_demand_actual`
    = 3599 rows, `analytics.dim_product` = 120 rows — exact match to the P1.4 session log.
  - The machine was under unrelated heavy load for most of this session (another session's test
    run; load average briefly above 13) — `import pandas` alone took over 20 minutes wall-clock at
    one point despite 0% CPU time, and the full test suite took ~12 minutes of wall time for what
    is normally a fast suite. Commands were left to finish rather than re-run, to avoid compounding
    the load; this explains the session's unusually long wall-clock time and is unrelated to any
    code correctness question.
- **Known limitations / decisions:** collection end-of-life stays unmodelled (see above) — a
  deliberate v1 scope cut, not an oversight; revisiting it means extending the P1.3 generator
  first, not inventing a rule inside the EDA. The IQR outlier check is disclosed as unstable on
  very sparse SKUs, even though that failure mode did not actually occur in this fixture (checked,
  not assumed). `was_stocked_out` is surfaced but never used to adjust `units_sold` — Phase 2's
  forecasting model (P2.2/P2.3) is where a decision about how to treat censored weeks must
  actually be made, not here.
- **Next task:** P2.2 — define the forecast experiment (target, grain, horizon, forecast origin,
  chronological validation), informed directly by this EDA's findings — particularly the 4.2%
  stockout-censoring share and the fact that no lifecycle segmentation is needed for this dataset.
- **Question I can now answer without AI:** why a product having fewer weeks of history than
  others is not automatically a lifecycle signal, and what check actually distinguishes "a data
  defect that happens to look like a lifecycle effect" from a real one.

### 2026-11-26 — P2.2 Forecast experiment design

- **Goal:** fix target, grain, horizon, forecast origin and validation strategy before any model
  is built in P2.3, so the evaluation cannot leak the future into training by construction.
- **Implemented:**
  - `docs/FORECAST_EXPERIMENT.md`: target = `units_sold` at the existing `product_id` x
    `week_start_date` grain; horizon = 13 weeks (matches the business planning horizon, not a
    modelling convenience); stockout-censored weeks kept as the raw target (no imputation,
    `was_stocked_out` surfaced as a lagged feature candidate and as an error-segmentation key for
    P2.3); a leakage-risk table (per-fold feature recomputation, `was_stocked_out` of the target
    week itself being unavailable at forecast time, the known `APPAREL-001` missing-week defect,
    full-history IQR flags not being reusable per fold).
  - **Found and disclosed a gap between business intent and the actual fixture:** `docs/BUSINESS_RULES.md`
    §3 states ~3 years of history "enough to estimate seasonality," but the real P1.3-generated
    sample only covers 30 weeks. Added a correction note directly on that table row rather than
    letting `FORECAST_EXPERIMENT.md` quietly contradict it. Consequence: no annual seasonality can
    be estimated or validated from this fixture, and a single 80/20 split would leave only one
    13-week test window.
  - **User-confirmed design choice:** rolling-origin backtest with a 13-week minimum training
    window (symmetric with the horizon) and a 1-week step, over the alternative of an 8-week
    minimum (more folds, less representative early folds) or a single chronological split (no
    sense of error variance). Produces exactly 5 origins on the current 30-week fixture.
  - `src/supply_planning/forecasting/split.py`: `rolling_origin_splits()` — builds the folds
    above from a sorted, de-duplicated weekly calendar; raises on unsorted or duplicate input
    instead of silently correcting it; returns an empty list (not an error) when there is too
    little history for even one fold.
  - `tests/test_forecast_split.py` (9 tests): fold count and train-window growth on the 30-week
    fixture, train/test disjointness and chronological ordering (the actual leakage check), test
    windows advancing across folds, the empty-list case, and the three input-validation errors.
- **Concepts learned:** why a random train/test shuffle is specifically wrong for time series
  (it lets a model trained on a later week "help" predict an earlier one, which can never happen
  at a real forecast origin); why evaluating only an averaged error across a 13-week horizon can
  hide a model that is accurate at lead week 1 and useless at lead week 13; why reporting one
  number from one split is not the same as measuring a split's variance.
- **Checks run and actual results:**
  - `python -m pytest tests/test_forecast_split.py` → `9 passed` (438s wall-clock; machine still
    under heavy unrelated load, consistent with the P2.1 entry).
  - `python -m pytest` (full suite) → `118 passed` (109 pre-existing + 9 new), no regressions.
    The machine was under memory pressure during this session (~112 MB free pages, several heavy
    apps open concurrently) rather than CPU contention — same swap-thrashing symptom already
    logged in the P2.1 entry, not a project issue.
- **Known limitations / decisions:** 5 backtest folds is thin and disclosed as such, not
  presented as a robust error-variance estimate. The missing-SKU-week imputation rule is named as
  a leakage risk here but deliberately left as a P2.3 decision, since it needs an actual model to
  evaluate sensitivity against. No model, baseline or feature has been built yet — this task is
  experiment design only.
- **Next task:** P2.3 — implement a seasonal-naive (or similar) baseline plus one statistical
  model, evaluated with `rolling_origin_splits`, reporting MAE/RMSE per lead week and segmented by
  `was_stocked_out`.
- **Question I can now answer without AI:** why a rolling-origin backtest is needed instead of a
  single chronological split when the forecast horizon is a large fraction of the available
  history, and what exactly "leakage" means for a time-series train/test split.

### 2026-11-27 — P2.3 Baseline and statistical model comparison

- **Goal:** evaluate a naive baseline against at least one statistical model, using the P2.2
  rolling-origin backtest, reporting MAE/RMSE per lead week and segmented by relevant groups —
  without assuming in advance that the statistical model would win.
- **Implemented:**
  - `src/supply_planning/forecasting/models.py`: `naive_forecast` (last observed week repeated);
    `holt_forecast` (additive-trend exponential smoothing, statsmodels `Holt`); `holt_winters_forecast`
    (additive trend + season, statsmodels `ExponentialSmoothing`, `seasonal_periods=4` labelled
    explicitly as an illustrative assumption, not a validated Alpiflow cycle — no business
    document defines a short demand cycle; 4 is the largest period that still leaves two full
    cycles inside the smallest 13-week training fold). All forecasts clipped at 0 (`units_sold`
    is never negative); fit failures return `NaN` rather than raising, so one pathological SKU
    cannot crash the whole backtest.
  - `src/supply_planning/forecasting/metrics.py`: `mae`, `rmse` (the roadmap's required
    metrics), plus `mse`, `rss`, `r_squared` as supplementary diagnostics (user-requested), each
    with the caveat under which it should be read; `summarize_errors` aggregates the long-format
    backtest table by any group of columns. MAPE is deliberately not implemented — `units_sold`
    is zero for a meaningful share of SKU-weeks, which makes a percentage error undefined or
    dominated by extreme rows (the roadmap's own caveat for MAPE).
  - `src/supply_planning/forecasting/evaluate.py`: `run_backtest` ties `split.py` and
    `models.py` together — one long-format row per (fold, product, lead week, model).
    `weekly_series_by_product` fills the one known missing SKU-week (`APPAREL-001`) with 0,
    **user-confirmed decision**, applied uniformly to the whole calendar rather than special-cased
    to that one SKU/week.
  - `tests/test_forecast_models.py`, `test_forecast_metrics.py`, `test_forecast_evaluate.py`
    (18 tests): naive correctness, Holt extrapolating a hand-built linear trend, negative-forecast
    clipping for both Holt and Holt-Winters, Holt-Winters learning a hand-built 4-week spike
    position, Holt-Winters returning `NaN` (not raising) on a training window shorter than two
    seasonal cycles, hand-calculated MAE/RMSE/MSE/RSS/R² including the zero-variance-actual NaN
    case, and backtest row-count/column/leakage-adjacent checks (`was_stocked_out` carried for
    the *forecasted* week, not the training weeks).
  - `notebooks/p2_3_baseline_vs_statistical.ipynb`: runs all three models over the real 5-fold
    backtest (120 products, 13 lead weeks, 23,400 result rows), reports MAE/RMSE/MSE/RSS/R²
    overall, by lead week (plot), by family, and by `was_stocked_out`; checks Holt-Winters'
    actual fit-failure rate rather than assuming `seasonal_periods=4` is numerically safe.
  - `requirements.txt`: added `statsmodels==0.14.5` (Holt and Holt-Winters only; naive needs
    nothing beyond pandas/numpy already present).
  - `README.md`: new P2.2/P2.3 sections with the real findings below, step 10 to reproduce the
    P2.3 notebook headlessly, test count corrected (`109` → `136`), known-limitations updated.
- **Concepts learned:** why `R²` can be negative (worse than forecasting the sample mean) and
  what that implies about a fitted trend/season on a short, noisy series; why MAPE is specifically
  unsuitable for intermittent, zero-heavy demand; why an unnormalised metric like RSS is only
  comparable across groups of equal size, unlike MSE.
- **Checks run and actual results:**
  - `python -m pytest tests/test_forecast_models.py tests/test_forecast_metrics.py tests/test_forecast_evaluate.py`
    → `18 passed`; full suite `python -m pytest` → `136 passed` (118 pre-existing + 18 new), no
    regressions.
  - `jupyter nbconvert --to notebook --execute` run twice independently; diffed every cell's text
    and image output between the two runs → byte-identical, confirming reproducibility directly.
  - **Real result, not assumed:** the naive baseline **beat both Holt and Holt-Winters on every
    metric, overall and in every product family** (overall MAE: naive 6.22, holt 7.60,
    holt_winters 7.81; overall R²: naive 0.35, holt −0.13, holt_winters −0.18). Holt-Winters had
    0% outright fit failures (0/600 fold×product combinations), though at least one
    `ConvergenceWarning` was observed during testing (suboptimal but non-crashing convergence,
    consistent with the NaN-only-on-real-failure design). Error is higher on `was_stocked_out`
    weeks for every model (e.g. naive MAE 11.2 censored vs. 6.0 observed) — expected per P2.1,
    not a model-specific weakness.
- **Known limitations / decisions:** `seasonal_periods=4` remains an illustrative, unvalidated
  assumption, not a confirmed Alpiflow cycle — the notebook reports this explicitly rather than
  treating a 0% fit-failure rate as validation of the assumption itself. The honest negative
  result (statistical models losing to naive) is reported as-is; no attempt was made to reframe
  it as a win. No replenishment logic has been touched — P2.4 is a separate, later component.
- **Next task:** P2.4 — translate the forecast into replenishment scenarios (lead time, stock
  position, inbound supply), keeping forecasting and replenishment policy as separate components.
- **Question I can now answer without AI:** why a negative R² is possible and what it says about
  a model relative to the trivial "always predict the mean" baseline, and why naive beating two
  more sophisticated models on this specific dataset is a real, reportable finding rather than a
  sign something was implemented incorrectly.

### 2026-11-28 — P2.3 follow-up: added Croston's method

- **Goal:** test, empirically rather than by assumption, whether a model built specifically for
  intermittent demand (as opposed to a generic trend/season model) could beat the naive baseline
  on this fixture — triggered by a user question about whether other model families (sigmoid,
  KNN, Fourier/"Riemann series") might raise R², which surfaced the more useful question of
  whether *any* added flexibility helps given only 13-17 training points, versus a method that
  targets the actual structure of this data (many zeros, occasional non-zero demand).
- **Implemented:**
  - `src/supply_planning/forecasting/models.py`: `croston_forecast` — Croston's method (1972).
    Smooths demand *size* and the *interval* between non-zero weeks separately (fixed
    `alpha=0.1`, a literature default, not tuned per SKU to avoid the same overfitting risk
    this method is meant to avoid), then forecasts flat at `size / interval`. Handles an
    all-zero training series (returns 0) and a single non-zero observation (falls back to the
    initial size/interval with no smoothing update) without special-casing either in the caller.
    Docstring discloses the known limitation up front: classic Croston is a positively biased
    estimator (Syntetos & Boylan, 2001); the bias-corrected SBA variant was not implemented, so
    this reports the textbook method's accuracy, not a corrected one.
  - `tests/test_forecast_models.py` (+3 tests): a full hand-calculated trace of the smoothing
    recursion (`alpha=0.5`, 3 non-zero observations), the all-zero case, and the single-non-zero
    case.
  - `notebooks/p2_3_baseline_vs_statistical.ipynb`: added `croston` as a fourth model in the same
    backtest (31,200 result rows, up from 23,400); section 2's markdown explains why it exists
    and its disclosed bias.
- **Concepts learned:** the difference between "more flexible model" and "better-suited model" —
  sigmoid/KNN/Fourier would all add *more* estimated parameters than Holt-Winters (which already
  loses to naive) on the same 13-17 training points, so they were unlikely to help for the same
  structural reason, not because they're the wrong algorithm family in general. Croston instead
  changes *what* is being smoothed (separating occurrence size from occurrence timing) rather
  than adding parameters to a trend/season model — that is why it actually helped.
- **Checks run and actual results:**
  - `python -m pytest tests/test_forecast_models.py` → `9 passed` (6 pre-existing + 3 new); full
    suite `python -m pytest` → `139 passed` (136 pre-existing + 3 new), no regressions.
  - `jupyter nbconvert --to notebook --execute` run twice independently; diffed every cell's text
    and image output → byte-identical.
  - **Real result:** Croston **beat naive on every metric, overall and in every product family**
    (overall MAE: croston 5.67 vs. naive 6.22 vs. holt 7.60 vs. holt_winters 7.81; overall R²:
    croston 0.51 vs. naive 0.35 vs. holt −0.13 vs. holt_winters −0.18). By family, e.g. NUTRI MAE
    10.76 (croston) vs. 11.64 (naive); PACK 1.74 vs. 2.25. Error is still higher on
    `was_stocked_out` weeks for every model including croston (10.2 censored vs. 5.5 observed) —
    consistent with P2.1, not a croston-specific weakness.
- **Known limitations / decisions:** `alpha=0.1` is a fixed literature default, not tuned — tuning
  it per SKU on this little data would reintroduce the same overfitting risk this method avoids.
  Classic Croston's positive bias (not the SBA correction) is the number actually reported.
  README's P2.3 section and known-limitations were updated to replace "naive wins" with
  "croston wins" as the dataset's best-performing model so far.
- **Next task:** P2.4 — translate the forecast into replenishment scenarios. Open question worth
  carrying in: if croston is adopted as the forecasting method, does its flat (no-trend)
  multi-week forecast change how lead time and safety stock should be set, compared to naive's
  flat forecast?
- **Question I can now answer without AI:** why a method that smooths occurrence size and
  inter-occurrence interval separately can outperform a method that smooths the series directly,
  specifically when the series is intermittent (many zeros) rather than continuously noisy.

### 2026-11-29 — P2.4 Replenishment scenario comparison

- **Goal:** replace P1.5's disclosed stand-in (`planning/run.py`: "until Phase 2 produces a
  real forecast, every week of the 13-week horizon ... is read from `analytics.fct_demand_actual`")
  with real P2.3 forecasts, and answer the actual Phase 2 business question
  (`docs/PROJECT_BRIEF.md`): does a forecast change a replenishment decision, and by how much -
  not just a demand number, as P2.3 already measured.
- **Implemented:**
  - `src/supply_planning/forecasting/scenarios.py`: `load_on_hand`/`load_confirmed_receipts`
    (two small queries deliberately mirroring, not refactoring, `planning/run.py`'s own SQL -
    P1.5's pipeline is already working and SQL-validated (`docs/POWER_BI_REPORT.md`); this
    comparison does not need to risk it for a few lines of duplicated SQL); `average_trailing_demand`
    (same ASM-03 safety-stock window as P1.5, computed from already-loaded data instead of a
    third query); `build_scenario_demand` (oracle vs. forecast-fed demand per product);
    `run_scenario`/`outcomes_to_frame` (calls P1.5's **unmodified**
    `compute_projected_inventory`/`propose_purchase_order` - only `weekly_demand` differs per
    scenario, keeping forecasting and replenishment separate components by construction, not
    just by convention).
  - **Real bug caught before it shipped, not by luck:** `build_scenario_demand`'s output dict
    keys were initially `pandas.Timestamp` (inherited from `series_by_product`'s index type).
    Verified directly (a throwaway `pd.Series.loc[date(...)]` call raised `KeyError`) that this
    would have silently zeroed out every confirmed purchase-order receipt in the comparison -
    `weekly_confirmed_receipts.get(week_start_date, 0)` in `projected_inventory.py` would never
    match a `Timestamp` key against the plain `datetime.date` keys SQL returns, defaulting to 0
    every time without raising. Fixed by converting `build_scenario_demand`'s *output* keys to
    plain `date` while keeping the *lookup* keys into `series_by_product` as `Timestamp` (the
    only type pandas' `DatetimeIndex.loc` actually accepts - also verified directly, not
    assumed). `tests/test_forecast_scenarios.py` asserts the output key type explicitly so this
    cannot regress silently.
  - `tests/test_forecast_scenarios.py` (8 tests): oracle vs. forecast-fed demand construction,
    the output-key-type regression test above, the trailing-average window, a full replay of
    `test_planning.py`'s own P1.5 hand-calculated example (OH=100, SS=30, shortage of 45 units
    at week 3) run through `run_scenario` instead of the raw functions directly - proof this
    module calls P1.5's logic correctly, not a reimplementation of it: missing-on-hand-snapshot
    skipping, and missing-lead-time flagged rather than raised (via a duck-typed stand-in for
    `Assumptions` with an incomplete `lead_time_weeks`, since the real `Assumptions` dataclass
    enforces completeness over all four families by construction and cannot represent this case).
  - `notebooks/p2_4_replenishment_scenarios.ipynb`: reuses the P2.2 fold with the most training
    history (17 weeks) as the planning origin - also the only choice that leaves exactly 13 real
    future weeks to serve as the **oracle** scenario (never knowable at a real forecast origin;
    kept only as an upper-bound reference). Compares oracle/naive/holt/croston on all 120
    products: how many get a shortage/proposed order/infeasible order, and - the real point -
    mean absolute **order-quantity error versus the oracle**, not demand error.
- **Concepts learned:** why a `datetime.datetime`/`pandas.Timestamp` is never `==` a
  `datetime.date` even on the same calendar day, and why that makes a wrong-type dictionary key
  a silent-failure bug (`dict.get(key, default)` returns the default, no exception) rather than
  a loud one - the kind of bug that needs an explicit regression test, not just a passing happy
  path. Also: why "forecast error" and "decision error" are different questions, and why
  checking whether a better forecast ranking survives through lead time/MOQ/safety stock is
  itself a real, falsifiable test rather than an assumption.
- **Checks run and actual results:**
  - `python -m pytest tests/test_forecast_scenarios.py` → `8 passed`; full suite
    `python -m pytest` → `147 passed` (139 pre-existing + 8 new), no regressions.
  - `jupyter nbconvert --to notebook --execute` run twice independently; diffed every cell's
    output between runs → byte-identical.
  - **Real result:** at the chosen origin (2026-06-22), all 120 products had an on-hand
    snapshot. 114-118 of 120 proposed orders were infeasible **in every scenario including
    oracle** - matching the already-known P1.5/README limitation (demand and inventory are
    generated independently in this fixture), confirming this is a pre-existing data-generation
    property, not something forecasting introduced. Mean absolute order-quantity error vs. the
    oracle: **croston 1.24, naive 2.05, holt 2.11** - the same ranking P2.3 found for demand-
    forecast error survived being passed through lead time, MOQ and safety stock.
- **Known limitations / decisions:** only one planning origin was tested (the fixture's last
  P2.2 fold) - a disclosed scope cut, not a claim the ranking holds at every origin in this
  fixture or in general. The infeasible-order rate is a known, pre-existing limitation of the
  synthetic data generator (P1.3), not re-investigated here. Nothing was written to
  `analytics.fct_projected_inventory` - this is a notebook-level comparison, not a change to
  P1.5's persisted pipeline.
- **Next task:** P2.5 — integrate forecast outputs into reporting (actuals, forecasts and
  errors distinguishable; dashboard metrics reconcile to saved evaluation results).
- **Question I can now answer without AI:** why a `Timestamp`-vs-`date` key mismatch fails
  silently instead of raising, and why that specific failure mode (a wrong dictionary key
  defaulting instead of erroring) is dangerous enough to deserve its own named regression test
  rather than being caught "by inspection."

### 2026-11-29 — P2.5 Streamlit reporting dashboard

- **Goal:** make the P2.3/P2.4 evaluation results persistent and build a reporting dashboard
  over them (user-requested: Streamlit, not Power BI, still blocked per
  `docs/POWER_BI_REPORT.md` §4.1), satisfying the roadmap's actual wording - "dashboard metrics
  reconcile to **saved** evaluation results" - which the notebooks alone could not satisfy,
  since nothing before this task was persisted anywhere.
- **Implemented:**
  - **User-confirmed architecture decision:** persist to two new PostgreSQL tables
    (`sql/007_forecast_evaluation.sql`: `analytics.fct_forecast_backtest`,
    `analytics.fct_replenishment_scenario`) rather than committed CSV files - consistent with
    `docs/ARCHITECTURE.md`'s "PostgreSQL as the analytical database," at the cost of the
    dashboard needing a live dev-DB connection to run (the CSV alternative would not have).
  - `src/supply_planning/forecasting/persistence.py`: `save_backtest_results`/
    `save_scenario_outcomes` (upsert via the existing `ingestion/db_writer.upsert_rows`) and
    `load_backtest_results`/`load_scenario_outcomes`. Row-shaping kept in separate, pure,
    unit-tested functions (`_backtest_rows`, `_scenario_rows`) from the DB-touching `save_*`
    wrappers - the same split already used in `ingestion/`/`planning/`.
  - **Real bug caught by actually running it, not assumed away:** `upsert_rows` built one SQL
    statement for *all* rows at once; the P2.3 backtest table (31,200 rows x 10 columns ≈
    312,000 bound parameters) exceeded Postgres' 65,535-parameter-per-statement wire-protocol
    limit (`OperationalError: number of parameters must be between 0 and 65535`). Fixed by
    batching `upsert_rows` itself (1,000 rows per statement) - a generic fix benefiting every
    existing caller (P1.4/P1.5), not a P2.5-specific workaround, since none of their row counts
    had ever been large enough to hit this limit before.
  - **Second real bug caught the same way:** `load_backtest_results`'s raw SQL columns
    (`actual_units`/`forecast_units`, matching the schema's `demand_units`-style naming
    convention) did not match the `actual`/`forecast` names `metrics.summarize_errors` expects
    from `evaluate.run_backtest`'s in-memory output - calling the exact same metrics function
    on saved vs. live results would otherwise behave differently, defeating the point of
    "reconciling to saved results." Fixed by renaming at load time; caught by actually running
    the dashboard's own computations end-to-end against the real database, not by reasoning
    about the schema in the abstract.
  - `src/supply_planning/forecasting/reporting.py`: `scenario_summary`,
    `order_quantity_error_vs_oracle` - extracted from the P2.4 notebook's inline code so the
    notebook and the dashboard call the identical function instead of two independent
    implementations of the same aggregation that could silently drift apart.
  - `notebooks/p2_3_baseline_vs_statistical.ipynb` / `p2_4_replenishment_scenarios.ipynb`:
    added a final persistence cell each (idempotent upsert); P2.4 refactored to call
    `reporting.py` instead of its own inline aggregation.
  - `dashboard/app.py` (Streamlit): two tabs - model comparison (overall/by-family error from
    `fct_forecast_backtest`, an actual-vs-forecast line chart for any selected fold/product) and
    replenishment scenarios (order/feasibility counts, order-quantity error vs. oracle, error by
    family from `fct_replenishment_scenario`). A "Known limitations" panel is open by default.
  - `tests/test_forecast_persistence.py` (4), `test_forecast_reporting.py` (2): the row-shaping
    date/NaN conversions, and both reporting aggregations against a hand-built outcomes table.
- **Concepts learned:** why a bulk multi-row INSERT has a hard parameter-count ceiling
  independent of row size, and why that ceiling only ever shows up once row counts get large
  enough - the kind of bug that passes every small-fixture test and only appears in production
  volume; why persisting the *same* column names a function already expects matters more than
  persisting "correct" or "descriptive" names, when the point of persisting is for that same
  function to behave identically on live and saved data.
- **Checks run and actual results:**
  - `python -m pytest` → `153 passed` (147 pre-existing + 6 new), no regressions.
  - Both notebooks re-executed against the real dev database after each fix; confirmed
    `analytics.fct_forecast_backtest` holds exactly 31,200 rows (4 models) and
    `analytics.fct_replenishment_scenario` exactly 480 rows (4 scenarios) - the same row counts
    the in-memory `results`/`outcomes` frames already had.
  - P2.4's notebook re-executed and diffed against its pre-refactor run after switching to
    `reporting.py` - byte-identical except row *order* in two printed tables (alphabetical vs.
    the hard-coded `["naive","holt","croston"]` list), confirming the refactor changed no numbers.
  - Ran the dashboard's own data-loading and aggregation code directly (outside Streamlit) end
    to end against the live database: every number matches the P2.3/P2.4 notebooks exactly (MAE
    croston 5.67/naive 6.22/holt 7.60/holt_winters 7.81; order-quantity error croston
    1.24/naive 2.05/holt 2.11).
  - **Not verified in this session:** the Streamlit UI's actual rendered page in a browser - the
    Chrome extension was not connected (`tabs_context_mcp` returned "Browser extension is not
    connected" on repeated attempts). The server was confirmed to start and respond `200` on
    `http://localhost:8501`, left running in the background. **Confirmed visually by the user
    the next session** (2026-11-30): both tabs, tables and the actual-vs-forecast chart render
    correctly.
- **Known limitations / decisions:** the dashboard requires a live PostgreSQL connection to run
  (the user's own architecture choice, over a CSV alternative that would not have needed one).
  P2.4's per-SKU weekly inventory-trajectory chart was not ported into the dashboard - a
  disclosed scope cut, not an oversight; the dashboard shows scenario-level outcomes, not that
  level of per-week detail.
- **Next task:** at the time, P2.6 — publish and explain the Phase 2 milestone. Superseded the
  next session by a new P2.6 (see below) after user feedback on model accuracy.
- **Question I can now answer without AI:** why Postgres' bound-parameter limit is a function of
  rows × columns, not rows alone, and why a fix to a shared low-level writer (`upsert_rows`)
  that benefits every existing caller is preferable to a one-off workaround scoped only to the
  table that happened to trigger the bug first.

### 2026-11-30 — Decision: extend demand history to ~4 years

- **Goal:** none yet implemented - this entry records the decision-making that led to a new
  roadmap task, triggered by the user looking at the P2.5 dashboard and judging the forecast
  "not accurate enough," then asking whether polynomial regression would help.
- **Discussion, not yet code:**
  - **Polynomial regression was explained, not implemented, as a likely worse choice**: with
    13-17 training points per fold, a degree-*d* polynomial has *d+1* parameters to estimate -
    more than Holt (which already loses to naive) - and critically, forecasting 13 weeks ahead
    is pure *extrapolation* beyond the fitted range, where polynomials of degree ≥ 2 are known
    to diverge (Runge's phenomenon), unlike exponential smoothing's damped extrapolation. Offered
    to implement and test it empirically (same pattern as Croston) rather than decide by
    argument alone; the user moved to a different, more structural question instead.
  - **User-proposed root-cause fix:** extend the dataset to ~4 years, directly addressing the
    gap `docs/FORECAST_EXPERIMENT.md` §3 already disclosed - `docs/BUSINESS_RULES.md`'s `ASM-10`
    originally assumed ~3 years "enough to estimate seasonality," but P1.3's generator only ever
    produced 30 weeks. More history would also finally make Holt-Winters' annual
    `seasonal_periods=52` testable, instead of the `=4` illustrative stand-in used since P2.3.
  - **Scope choice offered and confirmed by the user:** demand history only, not a full fixture
    regeneration (rejected: regenerating inventory/capacity/purchase-orders over the same
    extended window too - more consistent for P2.4, but re-opens P1.4/P1.5's already-validated,
    already-reconciled numbers for no reason tied to the actual forecasting question).
  - **Mechanism confirmed by reading the generator code, not assumed:** `generate_demand` is
    already a pure function of an arbitrary week list - no code change needed there. The real
    risk is that `random.Random(seed)` is consumed in `product x week` order, so simply passing
    a longer week list to one `generate_demand` call would silently change the random draws for
    the *existing*, already-shipped 2026-03-02→2026-09-21 weeks too - corrupting P1.5/P1.6/P1.7's
    reconciled numbers. The plan instead prepends a second, independent `generate_demand` call
    over only the new, earlier weeks, concatenated with the existing (untouched) rows - never
    regenerating what is already committed and validated.
- **Next task:** P2.6 — implement the above: generate ~178 new weeks of demand history
  (2026-03-02 minus ~4 years), verify the existing weeks are byte-identical after ingestion,
  then re-run P2.1 through P2.5 on the combined history and report whatever the real numbers
  turn out to be - including testing the user's polynomial-regression question properly once
  there is enough history for it to be a fair comparison.
- **Question I can now answer without AI:** why calling the same generator function with a
  longer input list can silently change outputs for inputs that were already in the shorter
  list, when the function consumes a single seeded random stream in a fixed iteration order -
  and why that specific risk, not the business logic, is what dictated the "prepend, never
  regenerate" implementation choice.

### 2026-11-30 — P2.6 part 1: extended demand history, generated and verified

- **Goal:** implement the P2.6 decision from the entry above - prepend ~4 years of demand
  history without touching anything already validated - and verify it thoroughly before
  re-running any Phase 2 analysis on top of it.
- **Implemented:**
  - `scripts/generate_demand_history_extension.py`: regenerates `calendar.csv` over the
    combined range in one call (pure function of dates - the script itself asserts, and
    raises if not, that all 210 existing days come back with identical `week_start_date`/
    `iso_year`/`iso_week_number` before writing anything); generates the new 178 weeks of
    `demand_actual.csv` via a **second, independent** `generate_demand(... seed=2026)` call
    over only the new week range, then concatenates with the existing committed rows read
    as-is (never regenerated). `data/sample/README.md` updated: new window, two new
    independently-generated edge cases (`APPAREL-001` missing at `2026-02-23`, `APPAREL-002`
    zero-run at `2022-10-03`..`2022-10-17`), explicit note that inventory/capacity/purchase-
    orders are deliberately untouched.
  - Ran the script; its own built-in check passed (210 existing calendar days byte-identical).
    Re-ran `scripts/run_ingestion.py` against the updated `data/sample/` - additive by
    construction (upsert on primary key): `demand_actual` read=24,958, missing=2 (both known
    edge cases); the other 4 already-known data-quality issues (inventory, purchase-order,
    capacity) were reported identically, confirming nothing else moved.
- **Concepts learned:** why "the script's own internal check passed" and "I diffed the actual
  committed files" are two different levels of verification, and why both are worth doing -
  the internal check validates the in-memory objects before writing; the file/DB diff catches
  anything that could still go wrong between "correct in memory" and "correct on disk/in the
  database" (e.g. a column-order or formatting mistake the internal check wouldn't see).
- **Checks run and actual results:**
  - `python -m pytest` → `153 passed`, unaffected (no test reads the committed CSVs or the
    live database by path/row-count).
  - **Exhaustive verification, not a spot check:** loaded the pre-extension `demand_actual.csv`
    backup and every row `analytics.fct_demand_actual` now has for the original
    `2026-03-02..2026-09-21` window, compared all 3,599 rows on `(product_id, week_start_date,
    units_sold, was_stocked_out)` - **0 differing rows**. A single spot-check
    (`APPAREL-001`/`2026-03-02` = 13 units, unchanged) had already passed first; the full
    comparison across every row is the real acceptance criterion, not the spot check alone.
  - `analytics.fct_demand_actual` now holds 24,958 rows, `2022-10-03` → `2026-09-21` (208
    weeks, exactly 4 years).
- **Known limitations / decisions:** `inventory_snapshot`, `purchase_order_line` and `capacity`
  remain exactly as they were (30-week window) - a deliberate scope decision, not an
  inconsistency to fix; P2.4-style replenishment scenarios over the extended window are not
  possible without extending those tables too, which was explicitly ruled out for this task.
- **Next task:** re-run P2.1 (done, see below), then P2.2 (fold design - more training weeks
  now available), P2.3 (model comparison, including a real test of the user's polynomial-
  regression question now that annual seasonality is testable), P2.4, P2.5.
- **Question I can now answer without AI:** the difference between verifying a data
  transformation by checking the code's own internal consistency versus checking the actual
  bytes it produced end to end - and why a bug can exist in the gap between those two even when
  both look fine in isolation.

### 2026-11-30 — P2.6 part 2: P2.1 EDA re-run on the extended history

- **Goal:** re-run the P2.1 EDA notebook, unmodified, against the now-208-week
  `analytics.fct_demand_actual`, and report the real findings - not assume they would simply
  scale from the 30-week numbers.
- **Implemented:** no code changes - `notebooks/p2_1_demand_eda.ipynb` and
  `src/supply_planning/eda/demand.py` are fully generic over whatever is in the table, exactly
  as designed in P2.1. Re-executed twice independently (`jupyter nbconvert --execute`), diffed
  every cell's output between runs.
- **Concepts learned:** why a check written to be generic over "whatever data exists" (P2.1's
  original design goal) pays off later - re-running Phase 2's analysis on 7× more data required
  zero code changes, only new execution.
- **Checks run and actual results:**
  - Byte-identical outputs across the two independent re-executions.
  - **Real findings on 208 weeks, 24,958 rows:** 0 duplicates (unchanged); **2** missing
    SKU-weeks (both `APPAREL-001`, matching the two known edge cases exactly); **8** zero-demand
    runs of ≥3 weeks (up from 1) - 2 are the known planted edge cases, 6 occur incidentally over
    4 years, and 3 of those 6 are on weeks also flagged `was_stocked_out` (a real stockout, not
    a genuine zero - worth distinguishing, not folding into one "zero-demand" count); **4.0%**
    stockout-censored (was 4.2% - statistically the same ~4% generator rate over a larger
    sample); **84** SKU-weeks (0.3%) IQR-flagged, down from 0.7% - longer per-product series
    make the quartile estimate more stable, the exact mechanism the P2.1 notebook's own §5
    predicted as a risk on *shorter* series, now observed working in the expected direction on
    longer ones; still 0 zero-width/sparse-demand failures. No real product-lifecycle signal,
    confirmed again at the new scale.
- **Known limitations / decisions:** the 6 incidental zero-demand runs were not individually
  investigated beyond checking `any_stocked_out` - that is already what the existing check
  reports; no new check was added for this re-run.
- **Next task:** P2.2 - revisit the fold design (more training weeks now available per origin)
  and `docs/FORECAST_EXPERIMENT.md`'s §3 limitation, which specifically described the 30-week
  gap this task just closed.
- **Question I can now answer without AI:** why more zero-demand runs appearing with more data
  is an expected statistical consequence of a fixed per-week probability, not evidence that
  the longer history is somehow lower-quality than the original 30 weeks.

### 2026-11-30 — P2.6 part 3: P2.3 model comparison redesigned and re-run

- **Goal:** redesign the backtest folds now that 208 weeks exist, add the models the extended
  history finally makes possible (seasonal-naive, a real annual Holt-Winters), and give the
  user's polynomial-regression question (raised while looking at the P2.5 dashboard) an actual
  empirical answer instead of the argument-only answer given at the time.
- **Implemented:**
  - **Fold redesign** (`docs/FORECAST_EXPERIMENT.md` §3): minimum training window raised from
    13 to **104 weeks** (verified directly against `statsmodels` - `ExponentialSmoothing` with
    `seasonal_periods=52` raises below 104 observations, fits at exactly 104, confirming the
    boundary rather than assuming it); step raised from 1 to **13 weeks (= the horizon)**, so
    test windows no longer overlap. Result: 8 independent folds instead of 5 overlapping ones.
  - `src/supply_planning/forecasting/models.py`: added `seasonal_naive_forecast` (repeat the
    value from `season_length` weeks earlier, `NaN` if not enough history - impossible before
    P2.6, trivial now) and `polynomial_forecast` (`np.polyfit`/`np.polyval` on the time index,
    clipped at 0, `NaN` on a degenerate fit). Changed `holt_winters_forecast`'s default
    `seasonal_periods` from 4 to **52** now that every fold has enough history for it to be the
    real thing rather than the old "4-4-5 fiscal month" stand-in; kept callable with
    `seasonal_periods=4` explicitly for a direct before/after comparison.
  - `tests/test_forecast_models.py` (+6): `seasonal_naive` matching a hand-built example and
    its `NaN` fallback; `polynomial` exactly recovering a noise-free line (degree 1) and
    parabola (degree 2) by construction, clipping negative forecasts, and `NaN` on a
    one-point degree-2 fit (verified directly that `np.polyfit` raises `LinAlgError` there,
    not a silent bad result, before writing the test).
  - `sql/007_forecast_evaluation.sql`: widened `fct_forecast_backtest.model`'s `CHECK`
    constraint to the new model names (`seasonal_naive`, `holt_winters_52`, `holt_winters_4`,
    `polynomial`), dropping the bare `holt_winters` name it replaces. Applied to the live
    database as `TRUNCATE` (the old 5-fold-era rows describe a backtest design that no longer
    exists, not a continuation of it) followed by `DROP`/`ADD CONSTRAINT` in one transaction -
    truncate first, since Postgres validates a new `CHECK` against existing rows immediately
    and the old `holt_winters` rows would otherwise fail it before being removed.
  - `notebooks/p2_3_baseline_vs_statistical.ipynb`: rebuilt with the new folds and 7 models
    (naive, seasonal_naive, holt, holt_winters_52, holt_winters_4, croston, polynomial); added
    a section checking the polynomial model's actual largest/smallest forecast against the
    largest value ever observed, to test the divergence prediction directly rather than assert
    it.
- **Concepts learned:** why a prediction made from general theory (polynomial extrapolation
  diverges without a damping mechanism) can fail to materialise on specific real data (bounded,
  only mildly curved, large training sample) - the mechanism was correctly reasoned, but
  "mechanism exists" and "mechanism dominates on this data" are different claims, and only the
  second one is what actually matters for a result. Also: why Postgres validates a new `CHECK`
  constraint against a table's current rows *at the moment it is added*, not only for rows
  inserted afterward - so clearing data that would violate a new rule must happen first in the
  same transaction, not after.
- **Checks run and actual results:**
  - `python -m pytest tests/test_forecast_models.py` → `15 passed` (9 pre-existing + 6 new);
    full suite `python -m pytest` → `159 passed` (153 pre-existing + 6 new), no regressions.
  - `jupyter nbconvert --to notebook --execute` run twice independently; every cell's output
    diffed byte-identical between runs.
  - **Real result: `holt_winters_52` is the clear best model** (MAE 2.67, R² 0.84), a dramatic
    improvement over every model without annual seasonality, including the `holt_winters_4`
    stand-in it replaces (MAE 5.52, R² 0.20). `seasonal_naive` - impossible to even compute
    before this task - is second-best with *zero fitting* (MAE 3.04, R² 0.79). Full ranking:
    holt_winters_52 (2.67) < seasonal_naive (3.04) < croston (5.14) < polynomial (5.33) <
    holt_winters_4 (5.52) < holt (5.57) < naive (5.82).
  - **The polynomial-divergence prediction did not hold on this data**: largest forecast
    produced was 50 units against a maximum ever observed of 68 (0% of forecasts exceeded 10x
    the observed maximum). It still loses to both seasonal models (no seasonal component at
    all), but not because it diverged - reported exactly as found, not adjusted to match the
    original prediction.
  - `holt_winters_52`, `holt_winters_4` and `polynomial` all fit successfully on every one of
    the 960 (fold, product) combinations (0% failure rate each) - the longer training windows
    removed the convergence fragility `holt_winters_4` sometimes showed on the original 13-17
    week folds.
  - `analytics.fct_forecast_backtest` now holds 87,360 rows (8 folds x 120 products x 7 models
    x 13 lead weeks), confirmed written.
- **Known limitations / decisions:** the polynomial model's non-divergence is a property of
  *this* fixture's demand curvature, not a general defence of polynomial extrapolation for
  forecasting - the theoretical risk (Runge's-phenomenon-style blowup) remains real for series
  with a stronger trend or less training data; it just did not apply here, and that distinction
  is kept explicit in the README rather than generalised past what was actually shown.
- **Next task:** P2.4 - re-run the replenishment scenario comparison with the new best model
  (`holt_winters_52`) now part of the candidate set, and a planning origin chosen from the new
  8-fold design.
- **Question I can now answer without AI:** why "my theoretical prediction was wrong" is a
  reportable, useful result in an empirical comparison, not a failure to hide - and why the
  right response to a wrong prediction is to state precisely what did happen, not to quietly
  drop the prediction from the writeup.

### 2026-12-01 — P2.6 part 4: P2.4 replenishment scenarios re-run

- **Goal:** re-run the replenishment scenario comparison with the P2.3-redesigned model set,
  now that `holt_winters_52` and `seasonal_naive` exist and `holt`/`holt_winters_4` have already
  lost to `naive` in the re-run P2.3 comparison - replacing them in the scenario set rather than
  carrying forward two models already known not to be competitive.
- **Implemented:**
  - `notebooks/p2_4_replenishment_scenarios.ipynb`: scenario set changed from
    `oracle/naive/holt/croston` to `oracle/naive/seasonal_naive/holt_winters_52/croston`,
    `scenario_summary` and `order_quantity_error_vs_oracle` reindexed accordingly; same planning
    origin as before (`2026-06-22`), now backed by 195 training weeks instead of 17 (the same
    origin, re-expressed against the extended calendar). No change to `scenarios.py`,
    `reporting.py` or the P1.5 planning functions - this task only changes which forecasts feed
    the existing, unmodified scenario machinery.
  - `sql/007_forecast_evaluation.sql` / live database: `fct_replenishment_scenario`'s `scenario`
    `CHECK` constraint widened the same way `fct_forecast_backtest.model` was in part 3
    (`TRUNCATE` before `DROP`/`ADD CONSTRAINT`, same reason - Postgres validates a new `CHECK`
    against existing rows immediately).
  - `dashboard/app.py`: scenario tab's `reindex(...)` list and the "Known limitations" panel text
    updated to match (see part 5 below for the dashboard task itself).
- **Checks run and actual results:**
  - `jupyter nbconvert --to notebook --execute` run twice independently; every cell's stream/
    data output compared after normalising Jupyter's stdout chunking (one cell was split into two
    stream objects on one run and one on the other - same underlying text either way) -
    **0 real content differences**.
  - **Real result:** `holt_winters_52` best (mean abs. order-quantity error vs. oracle **0.59**),
    `seasonal_naive` second (**0.68**), `croston` third (**1.02**), `naive` last (**2.05**) - the
    P2.3 demand-forecast ranking survives at the replenishment-decision layer, by a much wider
    margin than the original 30-week comparison (`croston 1.24 < naive 2.05 < holt 2.11`).
    114-118 of 120 proposed orders remain infeasible in every scenario including the oracle -
    unchanged, confirming this is still the already-documented P1.3 independent-generation
    artifact, not something the extended history or the new models introduced.
  - `analytics.fct_replenishment_scenario`: 600 rows (120 products x 5 scenarios), re-verified
    after re-running - same row count before and after (upsert, no duplication).
  - `python -m pytest` -> `159 passed`, unaffected (no test asserts a specific scenario name).
- **Known limitations / decisions:** still only one planning origin tested (same disclosed scope
  cut as the original P2.4) - the extended history makes more origins available but testing
  several was not in scope for this re-run. `holt` and `holt_winters_4` are dropped from the
  scenario set entirely, not kept alongside the new models for a four-way comparison - a
  deliberate cut since both already lost to `naive` in P2.3's re-run, so keeping them would only
  add noise to the table, not a useful comparison point.
- **Next task:** P2.6 part 5 - re-run P2.5 (dashboard) against the refreshed saved tables.
- **Question I can now answer without AI:** why dropping a model that already lost on forecast
  accuracy (P2.3) from the replenishment comparison (P2.4) is not "hiding a bad result" but
  avoiding a comparison that was never going to change the planning decision.

### 2026-12-01 — P2.6 part 5: P2.5 dashboard re-run and reconciliation

- **Goal:** confirm the Streamlit dashboard built in the original P2.5 still reconciles exactly
  to the refreshed P2.3/P2.4 saved tables, since the dashboard reads `analytics.fct_forecast_backtest`/
  `analytics.fct_replenishment_scenario` directly rather than recomputing anything - no dashboard
  code change should have been *necessary* for the numbers to update, only for the hard-coded
  model-name lists (`reindex(...)`) that assumed the old scenario/model set.
  - `dashboard/app.py`: updated the two `reindex(...)` calls (model comparison tab reads directly
    from the saved table with no hard-coded list; scenario tab's summary table reindexed to
    `oracle/naive/seasonal_naive/holt_winters_52/croston`) and rewrote the "Known limitations"
    panel to state the 208-week history, the new best model, and the polynomial finding, removing
    the now-stale 30-week/`seasonal_periods=4` limitations it used to disclose.
- **Checks run and actual results:**
  - Called `persistence.load_backtest_results`/`load_scenario_outcomes` and
    `metrics.summarize_errors`/`reporting.scenario_summary`/`order_quantity_error_vs_oracle`
    directly against the live database - the exact functions `dashboard/app.py` calls - and
    confirmed the numbers match the P2.3/P2.4 notebooks exactly: `holt_winters_52` MAE 2.67/R²
    0.84 best model; `holt_winters_52` 0.59 < `seasonal_naive` 0.68 < `croston` 1.02 < `naive`
    2.05 mean abs. order-quantity error. This is the roadmap's literal P2.5 acceptance criterion
    ("dashboard metrics reconcile to saved evaluation results"), checked directly against the
    same code path the page runs, not inferred.
  - Started `streamlit run dashboard/app.py` - server responded `200` on `http://localhost:8501`
    (confirmed with `curl`), left running in the background.
  - **Not verified in this session, same blocker as the original P2.5 build:** the rendered page
    in an actual browser - the Chrome extension was not connected (`tabs_context_mcp` returned
    "Browser extension is not connected"). The original P2.5 entry hit the identical blocker and
    was confirmed visually by the user the following session; the same follow-up applies here.
  - `python -m pytest` -> `159 passed`, unaffected.
- **Known limitations / decisions:** the dashboard's rendered output is verified by computation,
  not by sight, in this session - disclosed explicitly in `README.md`'s P2.6 section rather than
  claimed as fully confirmed. This mirrors the original P2.5 session exactly and is an
  environmental limitation (no browser extension connection), not a design gap.
- **Next task:** P2.6 is now complete on every deliverable (P2.1-P2.5 re-run, all findings
  disclosed) except the one still-open visual dashboard check above - moved to `DONE` with that
  one item flagged, following the same precedent P2.5 itself set. Next active task is P2.7 -
  publish and explain the Phase 2 milestone.
- **Question I can now answer without AI:** why checking a dashboard's underlying function calls
  directly against the database is a real, independent verification of "the numbers are right,"
  even when the rendered page itself cannot be opened in this session - and why that is a
  different (weaker) claim than confirming the page visually, which is why both get stated
  separately rather than collapsed into one "verified" claim.

### 2026-12-01 — P2.7: stockout-censoring correction before model fitting

- **Goal:** the user reported P2.6's re-run errors were "still huge." Investigated before writing
  any code: the P2.6 backtest's `was_stocked_out` segment had **R² = −1.34** (worse than
  predicting the mean), the clearest single driver - every model since P2.1/P2.2 was fit on raw,
  possibly-understated censored demand, a gap disclosed from the start but never corrected
  (`docs/FORECAST_EXPERIMENT.md` §4's original decision only ever covered the *evaluation target*,
  not the *training input* - a distinction this task makes explicit for the first time). 20% of
  SKUs (24/120) also had negative R², concentrated in the low-volume `PACK` family - flagged as a
  *separate* question (P2.8), not assumed to share the same cause.
- **Design confirmed with the user before implementing** (`AskUserQuestion`): a censored training
  week is replaced by the median of the other, non-censored years at the same ISO week - the
  closest available estimate of "what this product usually sells this time of year," made
  possible at all by P2.6's 4-year extension. Confirmed empirically *before* committing to it: of
  5,757 (fold, product) censored-training-week occurrences across the real 8-fold backtest, only
  56 (~1%) have zero same-ISO-week, non-censored comparator inside that fold's own training window
  - a real, exercised fallback rule (keep the raw value), not a theoretical edge case.
- **Implemented:**
  - `src/supply_planning/forecasting/censoring.py`: `reconstruct_censored_weeks` (the correction,
    rounded to the nearest whole unit - see bug below) and `find_censored_weeks_without_comparator`
    (the fallback-rate diagnostic), both pure functions over whatever `pd.Series` they are given -
    leakage safety is enforced entirely by what each call site passes in, never by this module
    reaching outside it.
  - `evaluate.py`: new `weekly_stocked_out_by_product` (sibling to `weekly_series_by_product`,
    same reindex-with-default pattern); `run_backtest`'s training slice is corrected before any
    `forecast_fn` is called; `actual_test` is untouched.
  - `scenarios.py`: `build_scenario_demand` gained a required `stocked_out_by_product` parameter,
    applied to every scenario's training slice **except oracle** (`forecast_fn=None`), which by
    definition must stay the real recorded future, not a corrected version of it.
  - `docs/BUSINESS_RULES.md` `ASM-12` registers the method and its fallback as a labelled
    assumption; `docs/FORECAST_EXPERIMENT.md` §4 and §5 updated to distinguish "evaluation target
    unchanged" (still true) from "training input now corrected" (new), and to record the
    leakage-safety argument as its own row.
  - `tests/test_forecast_censoring.py` (7 tests: basic replacement, excluding other censored
    weeks from the comparator set, the no-comparator fallback, a no-op when nothing is censored,
    the missing-week-defaults-to-not-censored case, and both `find_censored_weeks_without_comparator`
    branches) + 1 integration test in `tests/test_forecast_scenarios.py` confirming
    `build_scenario_demand` actually passes the corrected series to `forecast_fn`, not the raw one.
  - `notebooks/p2_3_baseline_vs_statistical.ipynb`: no signature change needed - `run_backtest`
    applies the correction internally. `notebooks/p2_4_replenishment_scenarios.ipynb`: updated both
    `build_scenario_demand` call sites for the new parameter.
- **Bug found and fixed before trusting any result:** the first real run produced a 486KB cell
  output of repeated `FutureWarning`s - `comparators.median()` on an even-sized comparator set can
  land on a `.5` (e.g. `median(10, 11) == 10.5`), which pandas warns about when assigned into an
  `int64`-dtype `units_sold` series (a dtype downcast about to become an error in a future pandas
  version). Fixed by rounding the median to the nearest whole unit before assignment - the same
  reasoning `scenarios.build_scenario_demand` already applies to a model's forecast, since
  `units_sold` is a whole-piece count. Caught by actually running the real backtest, not by
  reasoning about the types in advance.
- **Concepts learned:** why "the evaluation target is never corrected" and "the training input is
  never corrected" are two *different* decisions, not one - P2.2 only ever committed to the first;
  conflating them would have meant either inventing a notion of true demand to grade against (ruled
  out) or leaving a known training bias in place forever (the actual problem this task fixes); why
  fixing a systematic *training* bias can make a model's *evaluation* error go up on the very
  segment the bias came from - the model now predicts closer to true demand, which disagrees more,
  not less, with a still-artificially-low recorded actual on exactly those censored weeks; why a
  selection-leakage risk (P2.8's per-SKU model choice) is a different failure mode than the temporal
  leakage this whole module is designed to avoid, worth flagging now rather than conflating later.
- **Checks run and actual results:**
  - `python -m pytest` → `167 passed` (159 pre-existing + 7 censoring + 1 scenario integration),
    zero `FutureWarning`s after the rounding fix (confirmed by re-running with warnings visible).
  - `jupyter nbconvert --to notebook --execute` run twice independently on both
    `p2_3_baseline_vs_statistical.ipynb` and `p2_4_replenishment_scenarios.ipynb`; every cell's
    real output content compared between runs → **0 differences** on both notebooks.
  - **Real result, P2.3 (overall, `holt_winters_52`):** MAE 2.67→**2.59**, RMSE 3.80→**3.67**, R²
    0.84→**0.852** - a modest overall improvement (96% of weeks are non-censored and now benefit
    from a less-biased fit).
  - **Real result, P2.3 (`was_stocked_out=True` segment, `holt_winters_52`):** R² −1.34→**−1.48**,
    MAE 6.64→**6.89** - got *worse*, exactly as the mechanism above predicts, not papered over.
  - **Real result, P2.3 (by family, `holt_winters_52`):** `PACK` R² 0.26→**0.27** (flat); negative-R²
    SKU count 24/120→**25/120** (flat, within noise) - confirms `PACK`'s weakness and the erratic
    SKUs are **not** a censoring problem, exactly the question P2.8 now needs to answer instead.
  - **Real result, P2.4 (mean abs. order-quantity error vs. oracle):** `holt_winters_52`
    0.59→**0.10**, `seasonal_naive` 0.68→**0.17** - a dramatic improvement in the actual
    replenishment decision, `croston` 1.02→1.11 (slightly worse), `naive` unchanged at 2.05.
    `holt_winters_52`'s total proposed quantity (6,712) is now within 6 units of the oracle's
    (6,718) across all 120 products.
  - `analytics.fct_forecast_backtest` (87,360 rows) and `analytics.fct_replenishment_scenario`
    (600 rows) re-verified unchanged in row count after the re-run (idempotent upsert).
- **Known limitations / decisions:** the censored-segment regression is disclosed as an expected
  side effect of the fix, not hidden or averaged away - a reader comparing only the overall number
  could miss it if the segmented table weren't still reported (§4's point above). `PACK` and the
  negative-R² SKUs remain unresolved - explicitly carried forward to P2.8, not silently folded into
  this task's scope. `croston`'s small regression (1.02→1.11) was not investigated further - it was
  already the third-best model by a wide margin either way, not a result this task needed to
  explain to answer the user's question.
- **Next task:** P2.8 - per-product ("champion") model selection, the user's own follow-up
  question, with its own open design question (selection leakage) to resolve with the user before
  any code, per `docs/ROADMAP.md`.
- **Question I can now answer without AI:** why a fix that provably reduces training bias can
  still make a specific evaluation segment's error go up, and why that is a sign the fix is
  working as intended rather than a sign it failed.
- **Documentation follow-up (same day, user-requested):** the user asked for the R² finding and
  the possible model-quality trajectories to be written somewhere durable rather than left
  scattered across this log. Added `docs/FORECAST_EXPERIMENT.md` §7 - one consolidated table of
  the three weak spots (censored weeks, `PACK` family, the 25 negative-R² SKUs) each with its
  diagnosed cause, and five possible next trajectories (P2.8 champion selection, a narrower
  family/volume-tiered version of it, true demand-uncensoring - explicitly rejected and why,
  additional features, or accepting the current state) - none of them decided or implemented yet,
  listed so the choice is deliberate. `README.md`'s "Known limitations" section rewritten to point
  at §7 instead of restating it, and to correct three bullets that still described the pre-P2.6/
  P2.7 numbers (the old 30-week negative-R² finding, `seasonal_periods=4`, and the pre-P2.7
  order-quantity ranking) - left uncorrected, those would have directly contradicted the P2.6/P2.7
  sections just above them in the same file.

### 2026-12-06 — P2.8: per-product ("champion") model selection

- **Design decided with the user before any code**, resolving P2.7's open question: picking the
  lowest-MAE model per SKU on the same folds that then score it is a different kind of leakage
  (selection leakage) than this module's existing temporal-leakage safeguards. Agreed scheme:
  **nested, leave-one-fold-out** - for each of the 8 rolling-origin folds, the champion per SKU is
  chosen using only the other 7 folds, then scored only on the fold held out from that choice, so
  every fold gets a turn as the honest, never-seen-during-selection test.
- **Candidate pool reduced from 7 to 4 models** (`holt_winters_52`, `holt`, `croston`, `naive`),
  confirmed with the user: an exploratory per-SKU win-count pass (direct read of the already-
  persisted `analytics.fct_forecast_backtest`, no model refit) showed `seasonal_naive`,
  `holt_winters_4` and `polynomial` are never the lowest-MAE model on more than a handful of SKUs
  and never on `PACK`. Dropping them is a legibility scope cut, not a compute saving - nested
  selection re-slices the existing table regardless of pool size, it never refits a model.
- **New module**: `src/supply_planning/forecasting/champion_selection.py`
  (`_select_champion_per_product`, `nested_champion_backtest`) - reuses `metrics.summarize_errors`
  for the inner per-fold selection step rather than recomputing group-wise MAE from scratch.
- **Tests**: `tests/test_champion_selection.py`, 4 tests. The central one constructs two models
  that are each *perfect on one fold and bad on the other*, then asserts the model selected for a
  held-out fold is the one that was bad *on that very fold* but good on the other - the only way
  to prove the held-out fold's own error never leaked into its own selection. Also covers: every
  fold gets a turn, selection is independent per product, and a candidate that is always `NaN` in
  the selection pool is never picked (`idxmin` skipping `NaN` rather than erroring).
- **Checks run and actual results:**
  - `python -m pytest` (`PYTHONPATH=src`) → **171 passed** (167 pre-existing + 4 new), 0 failures.
    (The previous session's attempt to run the suite live had hung and was killed without a root
    cause found - today's clean run strongly suggests that was an environment issue, most likely
    `PYTHONPATH` or the dev Postgres instance's non-default port 5433, not a real test failure.)
  - `jupyter nbconvert --to notebook --execute --inplace` on the new
    `notebooks/p2_8_champion_model_selection.ipynb` - ran clean after adding the same
    `sys.path.insert` cell every other notebook in this repo already needs (the kernel's `cwd` is
    `notebooks/`, so `src/` is not importable without it - caught immediately by the first
    execution attempt failing with `ModuleNotFoundError`).
  - **Real result, overall (nested vs. always `holt_winters_52`):** MAE 2.589→**2.536**,
    RMSE 3.671→**3.628**, R² 0.852→**0.856** - a modest, honestly-measured improvement, not
    inflated by selection leakage.
  - **Real result, selection behaviour:** of 960 (fold, product) decisions, 786 still pick
    `holt_winters_52`, 99 pick `holt`, 74 pick `croston`, 1 picks `naive` - the 174 switches
    (18%) are almost entirely concentrated on `PACK`, consistent with `holt_winters_52` never
    winning there even in the earlier exploratory (leakage-unsafe) pass.
  - **Real result, `PACK` family (the specific test this task was designed for):** pooled R²
    0.270→**0.481**; nested selection improves the R² of **every one of the 20 `PACK` SKUs**
    over always-`holt_winters_52`; but **0/20 reach a positive R² either way**. Model choice helps
    `PACK` but is not its root cause - confirms and extends P2.7's finding (which already ruled
    out stockout censoring as the cause) rather than reversing it.
  - 0/12,480 held-out forecasts came back `NaN` - the reduced pool's `naive` always being usable
    meant selection never ran out of a viable candidate.
- **Concepts learned:** why choosing a model and scoring that choice are two different operations
  that must never share the same held-out data, even when the underlying forecasts themselves are
  already leakage-safe (P2.1-P2.7) - selection leakage is a property of the *choice*, not of any
  individual model's fit; why a nested/leave-one-fold-out scheme is the natural extension of the
  rolling-origin discipline already used everywhere else in this module, just applied one level
  up (to model choice instead of model fitting); why "it helped on every SKU in the segment we
  care about" and "it solved the segment's underlying problem" are different, separately
  reportable claims - both are true here, but only the first one.
- **Known limitations / decisions:** `PACK`'s weakness remains unresolved after P2.6
  (extended history), P2.7 (censoring correction) and now P2.8 (per-SKU model choice) - three
  different, honestly-tested hypotheses, three "helped a little, didn't fix it" results. No
  further investigation is planned within Phase 2; `docs/FORECAST_EXPERIMENT.md` §7's own
  "accepting the current state" trajectory is the de facto outcome for `PACK`, to be stated
  plainly rather than implied. No new persisted table or dashboard tab was added for this task -
  the notebook and this log are the deliverable, consistent with the roadmap's P2.8/P2.9
  acceptance criteria, which require neither.
- **Next task:** P2.9 - publish and explain the Phase 2 milestone (README validation-design
  write-up already extended with P2.8's section; still needed: a pass confirming the user can
  explain leakage/split/metrics unprompted, and a reviewer-agent pass with no unresolved
  blockers), per `docs/ROADMAP.md`. Separately, the user asked to close P1's BI deliverable with
  Streamlit rather than Power BI Desktop/Service (both blocked for environmental reasons,
  `docs/SESSION_LOG.md`'s P1.6 entries) while keeping the Power BI requirements documented in
  place for later - not yet actioned, P2 was prioritised first at the user's explicit request.
- **Question I can now answer without AI:** why picking the best-scoring option using the same
  data you then report that score on is a form of leakage even when every individual score was
  computed correctly and without any temporal leakage at all.

### 2026-12-06 — Ad hoc: PACK exploration, and a data-driven safety stock recommendation

- **Trigger**: user asked, after P2.8, to actually look at the raw `PACK` data rather than keep
  comparing models - "comment se répartit la donnée, est-elle linéaire ou pas". A second request
  followed: wire `safety_stock_weeks` to measured variance for `PACK`, then generalise to every
  family, moving "from making graphs to decision support."
- **`notebooks/PACK_exploration.ipynb`** (new): per-SKU CV and `pct_zero_weeks`, pooled
  distribution, representative time series, a pooled linear fit (`units_sold ~ time`), an ACF,
  and inter-demand-interval distribution. **Real findings, all contrary to the assumption that
  motivated trying Croston on `PACK` in the first place**: only 2.2% of `PACK` SKU-weeks are
  zero (median gap between sales = 1 week - not actually intermittent); CV is 0.25-0.55 for every
  `PACK` SKU (not "erratic" by the usual CV>1 rule); pooled linear-fit R² = 0.0007 (no trend);
  ACF at every lag up to 52, including lag 52 itself (0.016), falls inside or at the edge of the
  ±0.136 95% white-noise band for a series this length (no detectable autocorrelation, no annual
  cycle). Working hypothesis: `PACK` looks like noise around a stable, SKU-specific mean.
- **Tested that hypothesis** by adding `models.mean_forecast` (new, tested) and re-backtesting
  `PACK` with it instead of any of the P2.8 candidates, keeping `holt_winters_52` everywhere
  else. **Real result**: every `PACK` SKU's R² moves from the −0.26..−0.82 range to roughly
  −0.001..−0.12 - an order of magnitude closer to zero, pooled MAE 2.014→**1.648** - but none
  cross into positive territory. Explained why that is itself the expected signature of the
  hypothesis being true, not a failure of it: `r_squared`'s TSS uses each 13-week test fold's own
  *realized* mean, while the forecast uses the *training* window's mean - on genuinely
  structureless data the two differ by ordinary short-sample noise, so R² scatters around zero
  rather than landing reliably positive.
- **Design decided with the user before any code** for the follow-up ask (generalising to all
  families): service level `z=1.65` (95%, flat across families) and scope limited to a new,
  standalone module - no change to `planning/run.py` (P1.5, DONE), `forecasting/scenarios.py`,
  or the historical-data generator. This resolves a gap `ASM-08` ("service level target") had
  carried since it was first registered: specified in `docs/BUSINESS_RULES.md` but, per a grep of
  `src/` done in an earlier session, never wired into any computation at all.
- **New code**: `metrics.residual_std` (sample std of `actual - forecast` around its own mean,
  not RMSE - isolates the unpredictable part of forecast error from a systematic bias, which is
  what a safety buffer should cover) and `planning/safety_stock.py`
  (`recommend_safety_stock`) - pure function, `SS_units = z × residual_std × √lead_time_weeks`,
  compared row-by-row against each family's current flat `ASM-03` value.
- **`notebooks/safety_stock_recommendation.ipynb`** (new): residual std per SKU taken from
  whichever model each family already uses (`holt_winters_52` for FOOT/APPAREL/NUTRI,
  `mean_forecast` for `PACK`, reusing the same "mixed" backtest construction as
  `PACK_exploration.ipynb` §7), full-history average demand, `DEFAULT_ASSUMPTIONS.lead_time_weeks`
  and `.safety_stock_weeks` as the current baseline.
- **Checks run and actual results**: `python -m pytest` (`PYTHONPATH=src`) → **178 passed**
  (171 + 2 `residual_std` tests + 4 new safety-stock-sizing tests), 0 failures. Both new notebooks
  executed clean end-to-end via `jupyter nbconvert --execute`.
- **Real result, the comparison (120 SKUs, z=1.65)**: all four families are currently
  **over-protected** by the flat `ASM-03` rule, not only `PACK` - and the ranking is the opposite
  of the intuition that motivated this task. `NUTRI` gets the largest cut (2.0→**0.61** weeks,
  −553 units total) because it is the family `holt_winters_52` explains best (R²=0.814) - most of
  its variability is predictable trend/season, leaving little genuinely unpredictable residual to
  buffer relative to its own large average demand. `APPAREL` (3.0→1.45 wks, −606 units) and
  `FOOT` (3.0→1.99 wks, −605 units) are cut by roughly half for the same reason, more mildly.
  `PACK` - the family that triggered this whole investigation - gets the **smallest proportional
  cut** (2.0→1.46 wks, only −84 units total): with no learnable trend/season, its residual std is
  close to its raw demand std, so the original flat rule was already nearer to right for `PACK`
  than for the other three, despite `PACK` having by far the worst R².
- **Concepts learned**: why "it's noisy, so give it more safety stock" is the wrong framing in
  isolation - what matters is a family's residual variance *relative to what its flat assumption
  already assumed*, and a family that is easy to forecast can be *more* over-protected by a
  one-size-fits-all rule than a family that is hard to forecast; why a correctly-specified
  constant forecast on structureless data still does not guarantee a positive R² on a short test
  sample - TSS and the forecast are each anchored to a different window's mean.
- **Known limitations / decisions**: `ASM-03`'s flat per-family values were sized "by eye" (lead
  time and seasonality judgment, `docs/BUSINESS_RULES.md` §5's own "why it is plausible" column),
  not from measured forecast accuracy - this comparison is the first time the two have been put
  side by side. Scope deliberately stops at the comparison: `DEFAULT_ASSUMPTIONS`,
  `planning/run.py` and `forecasting/scenarios.py` are unchanged, so nothing about the live
  replenishment pipeline's behaviour has actually changed yet - only a recommendation exists.
  `average_weekly_demand` uses the raw (not stockout-censoring-corrected) full-history mean, the
  same convention `forecasting/scenarios.py`'s own trailing-average already uses, not a new
  correction introduced here.
- **Next task**: decide whether to actually wire this recommendation into `forecasting/scenarios.py`
  and/or `planning/run.py` (would need its own roadmap task and branch, since `planning/run.py` is
  a DONE Phase 1 deliverable), or treat this as a standalone decision-support artifact. Separately,
  P2.9 (Phase 2 milestone) and the P1.6-to-Streamlit documentation decision are both still open.
- **Question I can now answer without AI**: why a family with a worse R² is not automatically the
  family that needs more safety stock - the right question is how much *unexplained* variance is
  left relative to that family's typical demand, not how hard the family is to forecast in the
  abstract.

### 2026-12-06 — P1.6: Control Tower dashboard (Streamlit, replacing Power BI)

- **Goal:** close P1.6, left `BLOCKED` since 2026-11-22. The user asked to replace the planned
  Power BI report with a Streamlit dashboard (the same substitution already made for Phase 2's
  P2.5, for the same reason: no Windows, no work/school Microsoft account), while keeping
  `docs/POWER_BI_REPORT.md` as documentation rather than deleting or rewriting it.
- **Implemented:**
  - `src/supply_planning/planning/reporting.py` (new) — `shortage_overview`,
    `weeks_of_cover_by_family`, `capacity_utilisation_pct`, `otif_by_supplier`. Capacity and the
    shortage/coverage KPIs read the already-validated `analytics.v_capacity_utilisation` view and
    `fct_projected_inventory` table directly; only supplier OTIF needed a Python rebuild, because
    `analytics.v_supplier_otif` pre-aggregates to one row per supplier and can no longer be
    filtered by family/product the way the dashboard's acceptance criterion requires - the same
    "reconcile the formula, not a pre-aggregated result" choice `docs/POWER_BI_REPORT.md` §1.1
    made for its DAX measures, applied in pandas instead.
  - `dashboard/pages/1_Control_Tower.py` (new) - three tabs reproducing
    `docs/POWER_BI_REPORT.md` §3.1-§3.3 one for one: Shortage & Coverage (planning-origin,
    family and product filters; Weeks of Cover, no-forward-demand count, SKUs-with-shortage KPIs;
    a per-family bar chart; a per-SKU shortage-over-time line chart), Capacity (family and week-
    range filters; a 100%-reference-line Altair chart; row-level detail), Supplier Delivery/OTIF
    (family/product filters; a worst-to-best supplier bar chart; OTIF-lines/lines-due KPI pair).
    Same synthetic-data banner and disclosure text as the Power BI spec, reproduced verbatim where
    the wording was already agreed.
  - `tests/test_planning_reporting.py` (new, 4 tests) - hand-built `DataFrame`s checking each
    formula against the SQL views' exact rules (0-day OTIF tolerance, `cancelled_by_alpiflow`
    exclusion, ratio-of-sums vs. average-of-rows for capacity, origin-row-only for weeks of cover).
  - `requirements.txt`: pinned `altair==6.3.0` (already installed transitively via `streamlit`,
    now imported directly for the capacity chart's reference line).
  - `docs/ROADMAP.md`, `docs/ARCHITECTURE.md`, `README.md` updated to describe the Streamlit
    deliverable; `docs/POWER_BI_REPORT.md` kept **fully intact**, only its status header was
    amended to point at the superseding decision.
- **Concepts learned:** why Streamlit's "query live" model let most KPIs just reuse an existing
  SQL view unmodified (DirectQuery-like), while Power BI's Import-mode model forced every measure
  to be reimplemented as DAX regardless of whether the underlying view could already answer the
  filtered question; why a ratio aggregated across rows (ratio-of-sums) and the average of each
  row's own ratio (average-of-rows) are different numbers, and which one a KPI almost always wants.
- **Checks run and actual results:** `PYTHONPATH=src python -m pytest` -> **175 passed** (171 +
  4 new), 0 failures. Streamlit app started locally (`streamlit run dashboard/app.py`) and the
  Control Tower page was opened and driven in a real browser (Chrome via the `claude-in-chrome`
  extension - available this session, unlike the P1.6/P2.5/P2.6 sessions where it was not): all
  three tabs rendered, filters were exercised (family multiselect, planning-origin/week/product
  selectors), and every number was checked against `docs/POWER_BI_REPORT.md` §3.4's already-
  recorded SQL validation results - Weeks of Cover avg **1.98** (120 rows, 0
  `no_forward_demand`), **117** SKUs with shortage, capacity utilisation FOOT/2026-06-15
  **122.3%**, supplier OTIF **71/215 = 33.0%**. All four reconciled exactly.
- **Bug caught by that live check, not by the test suite:** the Weeks of Cover KPI card first
  computed `cover['avg_weeks_of_cover'].mean()` - the mean of `reporting.weeks_of_cover_by_family`'s
  four per-family averages (1.87) - instead of the plain row-level average over every selected
  SKU that the DAX measure actually specifies (1.98). The two differ because the first version
  silently re-weights every family equally regardless of its SKU count. Fixed by computing the
  KPI directly from the origin rows (`weeks_ahead = 0`) rather than from the per-family summary.
  `tests/test_planning_reporting.py` tests the module's functions correctly but does not cover
  this dashboard-page-level aggregation choice - a reminder that "the functions are tested" and
  "the page reads them correctly" are different, both-necessary claims.
- **Follow-up (same session, user feedback):** the user pointed out the raw "117 SKUs with
  shortage" count was not informative - too close to "almost every SKU," so it tells a planner
  nothing to act on. Checked against the live data before deciding anything: 96 of those 117 SKUs
  have **zero confirmed purchase-order receipt anywhere in the 13-week horizon** - with nothing
  ever added back to stock, a shortage for those SKUs is the guaranteed arithmetic result of the
  recurrence, not a planning signal. Presented the user two options (wire Phase 2's forecast into
  `planning/run.py`'s demand assumption vs. a dashboard-only split) and the user chose the
  dashboard-only fix, explicitly deferring the bigger P1.5-rewrite option. Implemented:
  `reporting.shortage_overview` gained a `has_confirmed_receipt` column (1 new test, plus an
  extra assertion on the existing hand-built example), and the Shortage & Coverage tab now shows
  a "needs attention" table (confirmed receipt, still short - 21 SKUs) with the other 96
  collapsed into a labelled "structural, expected" expander. Re-verified live in the browser.
  `PYTHONPATH=src python -m pytest` -> **176 passed** (175 + 1 new).
- **Second follow-up (same session, user feedback):** the user asked what the per-SKU
  "Projected shortage over time" line chart actually showed, since no model - not even a
  simple average - was visibly being fitted anywhere. Investigated before answering: the chart
  was not a forecast at all - `fct_projected_inventory.projected_shortage_units`'s demand input
  is read straight from `analytics.fct_demand_actual` for the "future" weeks too
  (`planning/run.py`'s own docstring: "until Phase 2 produces a real forecast... every week...
  is read from `analytics.fct_demand_actual`"), i.e. it silently assumes perfect knowledge of
  future demand - the same idea as P2.4's `oracle` scenario, just unlabelled here. Offered three
  options (add a clear caption, remove the chart, or leave it since the user only asked to
  understand it); the user chose to **remove the chart** entirely. Implemented: dropped the
  per-product selectbox and the chart block from `dashboard/pages/1_Control_Tower.py`. The same
  caveat still technically applies to every other number left on this tab (Weeks of Cover,
  shortage counts, the needs-attention/structural split) - not addressed here, the same deferred
  "wire P2's forecast into P1.5" task already noted covers it if the user wants it done properly
  rather than patched page by page.
- **Known limitations / decisions:** only one planning run exists
  (`planning_origin_date = 2026-05-04`), so the origin selector has a single option today -
  stated on the page itself, with `docs/POWER_BI_REPORT.md` §1.3's double-counting risk explained
  for when a second run is added. `docs/fiche_technique.md` (personal revision notes, dated
  2026-11-15) still describes the Power BI target architecture and was deliberately left
  unchanged - it is the user's own study document, out of scope for this task. This session's
  browser-automation access became unavailable partway through (same blocker class as several
  earlier sessions) - the chart removal was verified by code review and `py_compile`, not
  re-confirmed visually in a running browser; flagged for visual confirmation next session.
- **Next task:** P2.9 (Phase 2 milestone write-up, still open from the previous session) and the
  pending decision from the 2026-12-06 ad hoc session (on the `p2.8b-pack-safety-stock-
  exploration` branch, not yet merged) on whether to wire the measured safety-stock
  recommendation into `forecasting/scenarios.py`/`planning/run.py`. The same decision now also
  covers the Control Tower's Shortage & Coverage tab, which still silently uses real future
  demand rather than a forecast for every remaining number on it.
- **Question I can now answer without AI:** why a dashboard KPI can pass every unit test on its
  underlying functions and still show the wrong number - the bug lived in how the page combined
  two already-correct functions, a layer no function-level test can see. Separately: why a chart
  can be labelled "projected" and still contain zero prediction - "projected" described the
  balance-equation recurrence being carried forward in time, not the demand value fed into it.


### 2026-12-06 — P2.9: publish the Phase 2 milestone and make the repository presentable

- **Goal:** close P2.9, the last Phase 2 task, with an explicit second objective agreed at the
  start of the session: make the repository legible and credible to an industrial recruiter
  (production / supply-chain planning) *before* Phase 3 starts. Six gaps were identified against
  that objective before any edit — the single largest being that **the public GitHub repository was
  20 commits behind** (`origin/main` at `b6790c2`, end of P1.7): the whole of Phase 2 and the P1.6
  Control Tower dashboard were invisible to anyone opening the link.
- **Implemented, in order:**
  - **Documentation figures consolidated** (committed from the previous session's uncommitted work,
    +224/−62): `docs/BUSINESS_RULES.md` §4.5 (new) is now the single home for the four Phase 1 KPI
    values, `docs/FORECAST_EXPERIMENT.md` §7.0–§7.4 for every forecast and scenario figure. Two
    real documentation defects were found while doing it, not invented: `docs/ARCHITECTURE.md`
    named a table `analytics.fct_demand_forecast` that **was never built** (Phase 2 persists
    `fct_forecast_backtest` and `fct_replenishment_scenario` instead), and those two tables had no
    field definitions at all despite the project rule that every table is documented — now
    `docs/DATA_DICTIONARY.md` §9–§10, to the same standard as the Phase 1 tables.
  - **`p2.8b-pack-safety-stock-exploration` merged into `main`** (`--no-ff`), unmerged across two
    sessions: `planning/safety_stock.py`, `metrics.residual_std`, `models.mean_forecast`, two
    notebooks, and `ASM-08` revised to a flat 95% (`z=1.65`) — the first thing in the project that
    actually uses that assumption in a computation. `git merge-tree` was used first to see the
    conflict surface before merging: only `docs/SESSION_LOG.md`, where both sides append a
    2026-12-06 entry; resolved by keeping both, ad-hoc first, then the P1.6 entry that references
    it. `p1.6-power-bi-report` deleted (already contained in `main`).
  - **README restructured, 528 → ~215 lines**, with the per-task narratives moved *unchanged* into
    `docs/CASE_STUDY.md`. Nothing deleted, only relocated. The four dated result tables that later
    tasks superseded are now labelled as snapshots pointing at the current value — the progression
    (30-week fixture → 208 weeks → censoring correction → per-SKU selection) is the content.
  - **`docs/PROJECT_BRIEF.md` target role reframed** to production and supply-chain planning roles
    with an analytics remit, instead of one named company's internship. The user explicitly
    rejected adding a "how this transfers to aerospace/defence" section: the dataset is outdoor
    products and claiming sector transfer would be a claim the work does not support.
  - **`pyproject.toml`** (packaging with a `src` layout, the pytest config moved over from the now
    deleted `pytest.ini`, ruff config, `dev` extra pinning ruff), **`ruff format` repo-wide** (37
    files), and **every lint finding fixed rather than silenced**.
  - **`.github/workflows/ci.yml`** (ruff check + ruff format --check + pytest, every push and PR),
    **`docker-compose.yml`** (postgres:17 with `sql/` mounted as init scripts), **`LICENSE`** (MIT,
    which the README's "License / provenance" section had been claiming without a file).
- **Concepts learned:**
  - Why `zip(..., strict=True)` is a correctness tool and not a style preference. In
    `evaluate.run_backtest`, four sequences are zipped that are all exactly `horizon` long *by
    contract*; without `strict`, a model returning a shorter array would have been evaluated
    silently on fewer weeks than it was asked for, producing a better-looking metric from less
    data. The linter flagged a latent defect, not a formatting nit.
  - Why `residual_std` and `rmse` answer different questions: RMSE is the root mean *squared* error
    around zero and so conflates a systematic bias with unpredictable spread, while a safety buffer
    should cover only the part that cannot be corrected (`p2.8b`'s reasoning, now in `main`).
  - Why a `.pth` file can be present, correct and still ignored: Python 3.14's `site` skips `.pth`
    files the filesystem marks hidden, and on macOS the `__editable__…pth` that setuptools writes
    carries that flag — so `pip install -e .` reports success and the package stays unimportable.
    Diagnosed with `python -v` ("Skipping hidden .pth file") and `ls -lO`, fixed with
    `chflags nohidden`, and documented in the README rather than worked around silently. The flag
    came back on a later run, so the note matters.
- **Checks run and actual results:** `ruff check .` → **All checks passed**;
  `ruff format --check .` → **93 files already formatted**; `python -m pytest` → **184 passed**
  (176 before the `p2.8b` merge, which brought 8 tests), with **0 `DeprecationWarning`** (was 2 —
  `pd.Timedelta(days=N)` routes through NumPy's deprecated unit-less timedelta path, documented to
  become an error; `pd.Timedelta(N, unit="D")` does not). `pip install -e .` then an import *and* a
  script run with `PYTHONPATH` unset. The local database was queried directly to confirm the
  fixture still holds what the documents claim: 1 680 projected-inventory rows, **87 360** backtest
  rows, 600 scenario rows, 24 958 demand rows.
- **Not done, stated rather than implied:**
  - **No dashboard screenshots.** The `claude-in-chrome` extension was not connected this session
    (same blocker class as the P2.5/P2.6/P1.6 sessions). The README deliberately references no
    image file, so nothing is broken — but a reader still cannot see the dashboard without
    installing PostgreSQL, which is exactly the gap screenshots were meant to close.
  - **`docker-compose.yml` has never been executed.** The Docker daemon was not running on this
    machine. Its central assumption was checked statically instead — `sql/` contains no
    `CREATE ROLE` or `GRANT` (so the init scripts apply as-is under the compose role) and the
    `001`…`007` prefixes give the correct order — but "verified by reading" is not "verified by
    running", and the README presents it as a supported path.
  - Port 5433 is already taken on this machine by the project's own development instance, so the
    compose service would collide here; noted in the file itself with how to change it.
- **Next task:** P3.1 — Odoo data and API basics. Before that, two P2.9 acceptance criteria are
  still open by design: the spoken checkpoint (leakage, split strategy, metrics) and the reviewer
  agent pass.

#### Reviewer pass on P2.9, and what it found (same session)

The P2.9 acceptance criterion "reviewer agent has no unresolved blockers" was run before merging,
not after. It returned **two blockers, both in the README quickstart, both falsifiable by a reader
in under a minute** — and both were verified independently before being accepted:

1. **README step 5 destroyed the committed fixture, and its "byte-for-byte" claim was false.**
   `scripts/generate_sample_data.py` is pinned to `SAMPLE_START_DATE = 2026-03-02` and
   `SAMPLE_WEEK_COUNT = 30`, but the committed fixture spans **2022-10-03 → 2026-09-27 (208
   weeks)**: it is that script *followed by* `scripts/generate_demand_history_extension.py`, which
   the README never mentioned. Running the documented command therefore overwrote `calendar.csv`
   and `demand_actual.csv` with the 30-week window — deleting the annual cycle that
   `seasonal_naive`, `holt_winters_52` and every `docs/FORECAST_EXPERIMENT.md` §7 figure depend on,
   in tracked files. Confirmed by reading both scripts and the CSV date range. The "byte-for-byte"
   claim is additionally impossible by construction: `generator/run.py` writes
   `extracted_at=datetime.now(tz=UTC)` and `load_id=uuid4()` into every row, and the committed
   `demand_actual.csv` proves it — it carries **two** distinct `load_id`s, one per script. Fixed by
   replacing the step with a "Regenerating the fixture" section that documents both scripts, the
   consequence of running only the first, and exactly which columns are and are not deterministic.
2. **"Expected: exactly 4 data-quality issues" was stale; the real number is 5.** Verified by
   actually running `scripts/run_ingestion.py` rather than by reasoning: **Total issues: 5** — two
   missing SKU-weeks (`APPAREL-001` at `2026-02-23` *and* `2026-09-21`), one negative available
   stock, one rejected purchase-order line, one capacity overload. The "4" dated from a P1.4-era
   run on the 30-week fixture, before P2.6 injected the second missing week. The README now lists
   all five explicitly, so the check is self-describing.

Also fixed from the same review:

- `docs/FORECAST_EXPERIMENT.md` §7 claimed to be the single home for every forecast figure while
  the `p2.8b` results merged earlier in this session lived only in this log and two notebooks — and
  §7.4 called "a method built for low-count series for `PACK`, `holt_winters_52` elsewhere"
  *untested* when `notebooks/PACK_exploration.ipynb` had built and measured exactly that. New §7.4
  now carries the four `PACK` structure measurements, the `mean_forecast` result (pooled MAE
  2.014→1.648, per-SKU R² −0.26…−0.82 → −0.001…−0.12) and the safety-stock comparison table; §7.1's
  PACK row no longer says "not yet confirmed"; the old §7.4 bullet is rewritten to name what
  genuinely remains untested (a count-specific model).
- `docs/BUSINESS_RULES.md` §4.5 asserted that `README.md` links to it rather than restating its
  four values, which the restructured README does not do. Reworded to "maintained home" with the
  tie-break rule stated, instead of claiming a duplication that exists does not.
- `docs/CASE_STUDY.md`'s P2.2 section stated in the present tense that the sample "only covers 30
  weeks" and yields "exactly 5 folds" — superseded by P2.6, and unlabelled, against that file's own
  rule that superseded figures carry a snapshot label. Labelled.
- `docs/ARCHITECTURE.md` cited `data/sample/products.csv` and `data/sample/purchase_orders.csv`;
  the files are `product.csv` and `purchase_order_line.csv`.
- `CLAUDE.md` still named Salomon/Amer Sports in its disclaimer, the one place the repositioning
  missed. Generalised to "any real company's internal systems".
- `docker-compose.yml`: the healthcheck queried `fct_forecast_backtest`, which `sql/007` creates
  **first**, so the container could report healthy on an incomplete schema — now queries
  `fct_replenishment_scenario`, which it creates last. The port is also now published on
  `127.0.0.1` only, since the password in the file is a placeholder.
- `docs/DATA_DICTIONARY.md` §9 now records that `mean` is deliberately absent from the `model`
  `CHECK` even though `models.mean_forecast` exists — adding persistence to the notebook that uses
  it fails on the constraint, which is worth knowing in advance.
- **A corrupt git ref**: `.git/refs/remotes/origin/main` was unreadable (a 41-byte file that timed
  out on read), so every `git log --all` warned about a broken ref and the remote could not be
  compared against. Deleted and refetched — fully reconstructible data. That also corrected a
  number stated earlier in this entry: `main` is **20** commits ahead of `origin/main`, not 10;
  the first count was read off a truncated `git log` listing.

What the review verified clean, and is therefore worth trusting: an AST comparison of all 51
changed Python files found that every difference from the repo-wide `ruff format` is an import
rename/reorder, the `pd.Timedelta` unit change, or line wrapping — no behaviour change; all five
`zip(..., strict=True)` sites were property-tested across 360 model × series-length × horizon
combinations with zero length mismatches; and every published figure was re-derived independently
from the fixture and the `analytics` schema, matching to the digit.

### 2026-12-08 — P2.9 Publish and explain milestone (second session): dashboard screenshots
- **Goal:** Close the one gap the 2026-12-06 session could not close — the dashboards had never
  been captured, so the public repository asserted results no reader could see without installing
  PostgreSQL and replaying the pipeline.
- **Implemented:**
  - Six screenshots captured by the user and committed under `docs/screenshots/`: the three
    Control Tower tabs (shortage & coverage, capacity, supplier OTIF) and the two forecasting
    tabs, the model-comparison tab split into its table and its actual-vs-forecast chart.
  - New README section **"The dashboards"**, placed between "Results on the committed fixture" and
    "Getting started", pairing each image with the figure it demonstrates rather than restating
    the numbers a third time. `docs/screenshots/` added to the repository-structure tree.
  - Two naming defects fixed before committing: the directory had been created as
    `docs/Screenshots` with a capital S, which works on case-insensitive macOS and 404s on GitHub
    and Linux CI; and `04-forecasting-models_part1png.png` carried a malformed suffix. Renamed to
    `04a-forecasting-models-overall.png` / `04b-forecasting-models-actual-vs-forecast.png`.
- **Concepts learned:** A screenshot is the only artefact in this repository that no one can
  re-derive by re-running something — which is exactly why it has to be reconciled against the
  documented figures before it is trusted, not after. Case-only renames are also a real
  portability trap: `git mv` refuses them in one step on APFS, so the fix is a two-step rename
  through a temporary name.
- **Checks run and actual results:** Each of the six images read and compared line by line against
  the README's "Results on the committed fixture" table — weeks of cover **1.98**, **117** SKUs
  with a projected shortage at origin `2026-05-04`, `FOOT` capacity at **~122 %** in the week of
  2026-06-15 above the dashed 100 % line, OTIF **71 / 215**, `holt_winters_52` MAE **2.59** /
  R² **0.85** against `naive` **5.71** / **0.18**, `seasonal_naive` **2.88** / **0.82**, and mean
  absolute order-quantity error vs. the oracle **0.10** against **2.05**. All match; none was taken
  on a regenerated fixture. Every markdown image link in the README checked programmatically to
  resolve to a file on disk — the only non-resolving target is the CI badge, which is an absolute
  URL by design.
- **Known limitations / decisions:** The screenshots are static; the filters cannot be exercised by
  a reader — a public deployment was discussed and deliberately left out of scope, so that Phase 2
  closes as it was originally planned rather than growing a new workstream at the finish line. The
  `docker-compose.yml` is **still unexecuted** — the Docker daemon was down again this session.
  Deployment was deliberately kept out of P2.9: its acceptance criteria say nothing about it, and
  folding it in would have merged two roadmap tasks into one session.
- **Next task:** Phase 3 (P3.1) — ERP-to-APS Digital Transformation Simulator. Phase 2 is closed.
- **Question I can now answer without AI:** Why a dashboard screenshot has to be reconciled against
  the documented numbers before it is committed, and why a capital letter in a directory name can
  pass every local check and still break the published README.
