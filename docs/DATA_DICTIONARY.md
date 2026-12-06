# Data Dictionary — Alpiflow Supply Planning Control Tower

> **Disclaimer.** Alpiflow is a **fictional** company. Every field, value and example in this
> document is **synthetic**. See `docs/BUSINESS_RULES.md` for the business frame and the
> assumptions register, and `docs/ARCHITECTURE.md` for the three-schema data flow this dictionary
> feeds into.

- **Status:** v2 — P1.1, extended 2026-12-06 by P2.9 with the two Phase 2 output tables (§9, §10)
- **Date:** 2026-10-21, amended 2026-12-06
- **Scope:** the canonical field definitions for every table in `clean`/`analytics` — Phase 1
  (Supply Planning Control Tower, §1–§8) and the Phase 2 forecasting outputs (§9–§10). This is
  the level of detail that translates directly into the `CREATE TABLE` statements under `sql/`.

## 0. How to read this document

- Each table below states its **grain** first — the one sentence that says what one row means.
  Get the grain wrong and every join and every KPI downstream is wrong, silently.
- Fields are defined at the **`clean`/`analytics` level** (per `docs/ARCHITECTURE.md` §3): the
  canonical, typed, keyed shape. The `raw` schema will mirror whatever columns the P1.3 generator
  or source files actually produce — it is documented when P1.3 defines those files, and must map
  onto the business fields defined here.
- **Missing-data rule** is listed explicitly per table/field because the project rule is "report,
  never guess" — see `docs/ARCHITECTURE.md` §2, ingestion "does not" column.
- **Phase 2's output tables are defined in §9 and §10.** They were deliberately left undefined
  until the forecasting logic that produces them existed, rather than guessed at in advance —
  which is also why they are named for what they hold (a *backtest*, a *scenario*) and not the
  single `fct_demand_forecast` table P2.2 originally sketched. No table of that name exists.
- `fct_projected_inventory`, the P1.5 planning output, is defined in §8.

---

## 1. `dim_product`

**Grain:** one row per sellable unit — one SKU, size-level for the `FOOT` family (per
`docs/BUSINESS_RULES.md` §3, "main entity"). Example: a single running-shoe model in size 42 is
one row; the same model in size 43 is a different row.

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `product_id` | text | no | **PK** | — | Stable SKU code, assigned at the source. Natural key — no surrogate key is introduced in v1 because the dimension is small (~120 rows, `[ASM-01]`) and the code is already stable. |
| `product_name` | text | no | — | — | Human-readable name, for display only. |
| `family` | text | no | — | — | One of `FOOT`, `APPAREL`, `PACK`, `NUTRI` (`docs/BUSINESS_RULES.md` §1). Drives safety stock (`ASM-03`), lead time (`ASM-04`), MOQ (`ASM-07`) and capacity share (`ASM-11`) — all looked up by family in configuration, not stored redundantly here. |
| `size` | text | **yes** | — | — | Populated only for `FOOT` (e.g. `"42"`). `NULL` for every other family — this is a legitimate `NULL`, not missing data. |
| `unit_of_measure` | text | no | — | — | Constant `"piece"` for every row (`docs/BUSINESS_RULES.md` §3). Stored, not hard-coded, so a future unit change does not require a code change — but no conversion logic exists in v1. |

**Missing-data rule:** a row with a `NULL` or unrecognised `family` is rejected at ingestion and
reported, not defaulted to a guessed family — every downstream assumption lookup depends on it.

**Deferred (not a field in v1):** an `is_active` / end-of-life flag. `docs/BUSINESS_RULES.md` §6
decided in **P2.1** not to model collection end-of-life in v1 — the P1.3 generator gives every
SKU a full history, so there is no real end-of-life case to carry a flag for yet. Adding the
column now would still be inventing an answer with nothing to validate it against.

---

## 2. `dim_calendar`

**Grain:** one row per calendar date. Needed because inventory snapshots and purchase-order dates
are daily events, while demand and capacity are weekly (`docs/BUSINESS_RULES.md` §3) — this table
is what joins the two.

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `calendar_date` | date | no | **PK** | — | One plain date, no time component (`docs/BUSINESS_RULES.md` §3 — timestamps are reduced to UTC dates before storage). |
| `week_start_date` | date | no | — | — | The Monday of the ISO week containing `calendar_date`. Many `calendar_date` rows share one `week_start_date` — this is the join key to every weekly fact table. |
| `iso_year` | integer | no | — | — | ISO week-numbering year (can differ from the calendar year in the last/first days of December). |
| `iso_week_number` | integer | no | — | 1–53 | ISO week number within `iso_year`. |

**Source of truth:** generated in Python, deterministic — never sourced from an ERP
(`docs/ARCHITECTURE.md` §4). By construction it cannot be "missing"; it must simply be generated
far enough forward to cover the full 13-week planning horizon past the current date.

**Deferred (not a field in v1):** a `season_label` column. No P1 KPI consumes it — `[ASM-09]`
seasonality windows matter for Phase 2 forecasting, not for the four Phase 1 KPIs. Adding it now
would violate "select the smallest set needed for the first vertical slice."

---

## 3. `dim_supplier`

**Grain:** one row per supplier.

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `supplier_id` | text | no | **PK** | — | Stable supplier code. |
| `supplier_name` | text | no | — | — | Display name. |

**Deliberately excluded from this table:** `lead_time_weeks` and `minimum_order_qty`. Per
`docs/ARCHITECTURE.md` §4, lead time and MOQ are a **configuration** concern keyed by product
*family* (`[ASM-04]`, `[ASM-07]`), not a supplier master-data attribute — v1 has no credible
per-supplier lead-time source, and the planning logic must read one documented place, not two.
Putting them on `dim_supplier` would create a second, competing source of truth.

**Missing-data rule:** a purchase-order line referencing a `supplier_id` not present in this table
is rejected and reported — never silently inserted as a new supplier.

---

## 4. `fct_demand_actual` (sales)

**Grain:** one row per `product_id` × `week_start_date`. Demand is modelled **across the `D2C`
and `WHS` channels combined** — this is the v1 decision in `docs/BUSINESS_RULES.md` §1 ("Sales
channels"), because a single warehouse serves both and the replenishment decision is shared.

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `product_id` | text | no | **PK, FK → dim_product** | — | |
| `week_start_date` | date | no | **PK, FK → dim_calendar** | — | |
| `units_sold` | integer | no | — | piece | Gross units sold that week, all channels combined. `>= 0`. |
| `was_stocked_out` | boolean | no | — | — | `true` if the SKU was out of stock for at least part of the week, decided by P1.3 (`docs/BUSINESS_RULES.md` §6). Distinguishes "zero because no demand" from "zero (or reduced) because we could not supply it" — the second case is **censored** demand, not observed demand, and must not be fed to a forecasting model as if it were a true signal (relevant for P2.1). Added in P1.3, not guessed at ingestion time: only the generator (or, later, the real source) knows which case applies. |

**Missing-data rule — the important one:** every `product_id` that is active during a given
`week_start_date` **must have a row**, even when `units_sold = 0`. A missing row is a data-quality
defect (reported as `missing_sku_week`), not an implicit zero — a gap could equally mean "no
demand" or "the extract failed for that SKU." Collapsing the two would hide the second case.

**Known limitations, by explicit decision:**
- **Channel detail is not retained at this grain.** The `clean` layer may keep a per-channel
  breakdown closer to the source grain, but the Control Tower's planning fact aggregates to
  `product_id` × `week_start_date` only. A channel-level question cannot be answered from this
  table.
- **Returns are not modelled (P1.1 decision, `docs/BUSINESS_RULES.md` §6).** `units_sold` is
  gross; it is not corrected for later `D2C` sizing returns on `FOOT`. True consumer demand on
  `FOOT` is therefore slightly overstated. Accepted for v1 to avoid modelling the time lag between
  a sale and its later return before any schema exists; revisit in Phase 2 only if the EDA shows
  it matters.
- **Stockout censoring is decided (P1.3): a `was_stocked_out` flag is generated**, see the field
  table above. `units_sold` itself is still the raw count actually sold (possibly reduced by the
  stockout) — the flag tells the reader *that* censoring may have happened, it does not correct
  the number.
- **Promotions** (`promotion_flag`) — open question affecting P2.3, deferred for the same reason.

---

## 5. `fct_inventory_snapshot`

**Grain:** one row per `product_id` × `site_id` × `snapshot_date`. In v1 there is one snapshot
per week, taken at the planning origin (Monday morning, reflecting Sunday-evening stock —
`docs/BUSINESS_RULES.md` §3).

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `product_id` | text | no | **PK, FK → dim_product** | — | |
| `site_id` | text | no | **PK** | — | Constant `"WH-01"` in v1 (`docs/BUSINESS_RULES.md` §1). Kept as a real column, not a hard-coded assumption, so a future multi-site extension does not require a migration. |
| `snapshot_date` | date | no | **PK, FK → dim_calendar.calendar_date** | — | |
| `on_hand_qty` | integer | no | — | piece | Physical stock recorded at the source. `>= 0`. |
| `allocated_qty` | integer | no | — | piece | Stock already reserved to customer orders. `>= 0`. |

**`available_qty` is deliberately not a stored column.** It is a derived value,
`on_hand_qty - allocated_qty` (`[ASM-02]`), computed in `clean`/`analytics` — storing it would
create two sources of truth for one number. **If the subtraction would go negative, it is not
clamped to zero and not silently allowed through**: it is reported (`negative_available_stock`),
because it signals either a bad allocation or a stale snapshot, and clamping would hide exactly
the thing a planner needs to see.

**Missing-data rule:** if `product_id` has no snapshot for the current planning-origin week, the
SKU cannot be planned that week. This is reported as a blocker, not defaulted to `on_hand_qty = 0`
— zero stock is a real, meaningful value; "I don't know" is not the same fact and must not look
like it.

---

## 6. `fct_purchase_order_line` (purchase/supply)

**Grain:** one row per `order_id` × `product_id`. **Simplification, stated explicitly:** v1
assumes a given product appears at most once per purchase order — a split delivery is represented
by `status = partially_received` on that one line, not by a second line. If the P1.3 generator or
a later real source produces multiple lines for the same product on one order, this grain breaks
and must be revisited (tracked as a limitation, not silently worked around).

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `order_id` | text | no | **PK** | — | |
| `product_id` | text | no | **PK, FK → dim_product** | — | |
| `supplier_id` | text | no | **FK → dim_supplier** | — | Denormalised onto the line rather than a separate order-header table — v1 has no other header-level field that would justify the extra table. |
| `order_date` | date | no | — | — | Date the order was confirmed. |
| `promised_receipt_date` | date | no | — | — | The date promised **at confirmation**. Immutable once set — `docs/BUSINESS_RULES.md` §4.4 requires this specifically so a supplier cannot reschedule and still read as "on time." |
| `actual_receipt_date` | date | **yes** | — | — | `NULL` until a receipt event occurs. |
| `ordered_qty` | integer | no | — | piece | `> 0`. |
| `received_qty` | integer | **yes** | — | piece | `NULL` while the line is still open (`status` in `confirmed`, `partially_received`'s "not yet finally received" sense — see below). Becomes a number, possibly `0`, once a receipt event or a cancellation fixes its final value. `NULL` and `0` are **not** interchangeable: `NULL` means "outcome unknown", `0` means "confirmed zero received." |
| `status` | text | no | — | — | One of `draft`, `confirmed`, `partially_received`, `received`, `cancelled_by_alpiflow`, `cancelled_by_supplier`. The two cancellation reasons are kept **distinct** because `docs/BUSINESS_RULES.md` §4.4 treats them differently in the OTIF KPI: Alpiflow-cancelled lines are excluded from the OTIF denominator, supplier-cancelled lines count as a failure. Collapsing them into one `cancelled` value would silently break that KPI. |

**Missing-data rule:** a line with `status` in `confirmed`/`partially_received`/`received` and a
`NULL` `promised_receipt_date` is a data-quality defect, reported and excluded from the shortage
and OTIF calculations until fixed — never defaulted to `order_date + assumed lead time`. (The
family-level lead-time assumption `[ASM-04]` is used only to *propose new* orders in P1.5; it is
not a substitute for a missing promised date on an order that already exists.)

---

## 7. `fct_capacity`

**Grain:** one row per `site_id` × `family` × `week_start_date`
(`docs/BUSINESS_RULES.md` §4.3 — capacity is a shared resource within a family, tracked at family
grain, not at SKU grain).

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `site_id` | text | no | **PK** | — | Constant `"WH-01"` in v1. |
| `family` | text | no | **PK** | — | One of `FOOT`, `APPAREL`, `PACK`, `NUTRI`. |
| `week_start_date` | date | no | **PK, FK → dim_calendar** | — | |
| `available_capacity_units` | integer | no | — | piece/week | `= total_capacity_units × family_share` (`[ASM-05]` × `[ASM-11]`). Stored, not recomputed ad hoc in every query, so a configuration change is visible as a new row rather than a silent recalculation. |
| `planned_load_units` | integer | no | — | piece/week | Units of that family planned to be picked/shipped that week — sourced from the demand/supply plan, not from capacity. |

**Why this table needed a decision before it could be written:** `[ASM-05]` only specifies a
*single* 9,000 pieces/week figure for the whole site, but the KPI in `docs/BUSINESS_RULES.md`
§4.3 is defined at family grain. Splitting the total required a new, explicitly labelled
assumption — `[ASM-11]`, added in this task — rather than inventing a per-family number silently.
See `docs/BUSINESS_RULES.md` §4.3 and §5 for the resolution and its stated limitation (the split
is fixed, while a real warehouse could shift pickers between families within a week).

**Missing-data rule:** a week with no `fct_capacity` row for a family that has planned load is a
blocker — utilisation cannot be computed and must be reported, not treated as 0% or 100%.

---

## 8. `fct_projected_inventory` (P1.5 output)

**Grain:** one row per `planning_origin_date` × `product_id` × `week_start_date`. The origin is
part of the key, not metadata, so two planning runs on two different Mondays coexist instead of
overwriting each other — `docs/BUSINESS_RULES.md` §4's recurrence is re-run from scratch each time,
never patched in place.

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `planning_origin_date` | date | no | **PK, FK → dim_calendar** | — | The Monday the plan was computed from. |
| `product_id` | text | no | **PK, FK → dim_product** | — | |
| `week_start_date` | date | no | **PK, FK → dim_calendar** | — | At `weeks_ahead = 0` this is set to `planning_origin_date` itself — the recurrence's own `t=0` has no week of its own (see below), but a primary-key column cannot be `NULL`. |
| `weeks_ahead` | integer | no | — | weeks | `t` in the recurrence, `0`–`13`. |
| `demand_units` | integer | no | — | piece | `D_{s,t}`; `0` at `t=0`. |
| `confirmed_receipt_units` | integer | no | — | piece | `R_{s,t}`; `0` at `t=0`, and `0` for any week with no `confirmed`/`partially_received` order due — a known fact, not a gap. |
| `projected_inventory_units` | integer | no | — | piece | `PI_{s,t}` (`docs/BUSINESS_RULES.md` §4). **Not** constrained `>= 0` — negative is the shortage signal itself. |
| `safety_stock_units` | integer | no | — | piece | `SS_s` (`[ASM-03]`), constant across `t`, stored per row for self-contained querying. |
| `projected_shortage_units` | integer | no | — | piece | `max(0, SS_s - PI_{s,t})`. An "exception" is simply a row here with this `> 0`. |
| `weeks_of_cover` | integer | **yes** | — | weeks | `docs/BUSINESS_RULES.md` §4.1. **`NULL` except at `weeks_ahead = 0`** — a property of the origin, not of each week; the same "legitimate `NULL` depending on context" pattern as `dim_product.size`. |
| `no_forward_demand` | boolean | **yes** | — | — | Same rule as `weeks_of_cover`: populated only at `weeks_ahead = 0`. |

**Missing-data rule:** a product with no inventory snapshot at or before the origin, or missing a
demand figure for any week of the horizon, is excluded from this table entirely for that run and
reported (`missing_inventory_snapshot` / `missing_demand_data`) — never computed with an assumed
zero. A product whose family has no entry in the lead-time configuration is still written here
(the recurrence itself does not need lead time), but is skipped when generating a replenishment
suggestion, reported as `missing_lead_time`.

**Demand source, stated explicitly:** until Phase 2 produces a real forecast, every week of the
horizon — including weeks "in the future" relative to the origin — is read from
`analytics.fct_demand_actual`. This is a disclosed Phase-1 simplification, not a claim that real
future demand is known.

**Deliberately not a stored table:** capacity utilisation and supplier OTIF
(`docs/BUSINESS_RULES.md` §4.3, §4.4) need no new input data — they are two views,
`analytics.v_capacity_utilisation` and `analytics.v_supplier_otif`, computed directly from
`fct_capacity` and `fct_purchase_order_line` (`sql/006_planning_outputs.sql`).

---

## 9. `fct_forecast_backtest` (P2.3 output)

**Grain:** one row per `origin_week` × `product_id` × `week_start_date` × `model` — one rolling
origin's one forecasted week, for one SKU, under one model. The origin is part of the key for the
same reason as in §8: eight folds coexist rather than overwriting each other, which is what makes
a rolling-origin evaluation possible at all.

On the committed fixture this is 8 origins × 120 SKUs × 13 weeks × 7 models = **87 360 rows**.

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `origin_week` | date | no | **PK, FK → dim_calendar** | — | The fold's cut-off Monday: everything strictly before it is training data, everything from it onward is held out. |
| `product_id` | text | no | **PK, FK → dim_product** | — | |
| `week_start_date` | date | no | **PK, FK → dim_calendar** | — | The forecasted week. |
| `model` | text | no | **PK** | — | `naive`, `seasonal_naive`, `holt`, `holt_winters_52`, `holt_winters_4`, `croston`, `polynomial`, enforced by `CHECK`. **`mean` is deliberately absent**: `models.mean_forecast` exists and is used in `notebooks/PACK_exploration.ipynb` (`docs/FORECAST_EXPERIMENT.md` §7.4), but that notebook never persists its results, so the constraint was never extended. Adding persistence there requires widening the `CHECK` first — it will fail on the constraint, not on review. `holt_winters_4` is kept only as a before/after comparison point against the real annual period, not as a candidate in its own right. |
| `family` | text | no | — | — | Denormalised from `dim_product` so the dashboard can filter by family without a join. |
| `lead_week` | integer | no | — | weeks | `1`–`13`: how far ahead of `origin_week` this forecast reaches. Lets error be reported by horizon, which is what a planner actually cares about. |
| `was_stocked_out` | boolean | no | — | — | Denormalised from `fct_demand_actual`. Marks a week whose *recorded* demand is censored (understated). Used to report error on that segment separately — never to drop the row. |
| `actual_units` | integer | no | — | piece | The recorded demand the forecast is graded against. **Never corrected**, even when `was_stocked_out` is true (`ASM-12`): there is no way to know true demand, only to avoid feeding a known-biased number into a *fit*. |
| `forecast_units` | double precision | **yes** | — | piece | **`NULL` when a model genuinely failed to fit** that fold/SKU — `holt_winters_forecast` returns `NaN` rather than raising (`src/supply_planning/forecasting/models.py`). A disclosed property of the model, recorded rather than hidden by dropping the row. |
| `computed_at` | timestamptz | no | — | — | When the backtest that wrote this row ran. |

**Column-name gotcha, stated because it bites:** `load_backtest_results`
(`src/supply_planning/forecasting/persistence.py`) renames `actual_units`/`forecast_units` back to
`actual`/`forecast` on read, because that is what the in-memory output of `evaluate.run_backtest`
and the metric functions in `forecasting/metrics.py` are written against. Without the rename the
same metric code would behave differently on live versus saved results, which would defeat the
purpose of reconciling a dashboard to saved evaluation results.

**Idempotency:** written through the same `upsert_rows` helper as P1.4/P1.5, so re-running a
notebook overwrites its own rows and never duplicates them.

---

## 10. `fct_replenishment_scenario` (P2.4 output)

**Grain:** one row per `planning_origin_date` × `product_id` × `scenario` — one scenario's
replenishment outcome for one SKU at one planning origin. On the committed fixture this is
1 origin (`2026-06-22`) × 120 SKUs × 5 scenarios = **600 rows**.

| Field | Type | Nullable | Key | Unit | Description |
|---|---|---|---|---|---|
| `planning_origin_date` | date | no | **PK, FK → dim_calendar** | — | The Monday the scenario was planned from. |
| `product_id` | text | no | **PK, FK → dim_product** | — | |
| `scenario` | text | no | **PK** | — | `oracle`, `naive`, `seasonal_naive`, `holt_winters_52`, `croston`, enforced by `CHECK`. **`oracle` is a perfect-information upper bound, never a usable policy** — it is the stand-in P1.5 used before any forecast existed, kept only as the reference every real scenario is measured against. |
| `family` | text | no | — | — | Denormalised from `dim_product`. |
| `has_shortage` | boolean | no | — | — | Whether this scenario's projected inventory breaches safety stock anywhere in the 13-week horizon. |
| `shortage_week` | integer | **yes** | — | weeks | `1`–`13`, the first breaching week. `NULL` when `has_shortage` is false. |
| `shortage_units` | integer | no | — | piece | `0` when there is no shortage — a known zero, not a gap. |
| `proposed_quantity` | integer | no | — | piece | The suggested order quantity, after MOQ rounding (`ASM-07`). `0` when no order is proposed. |
| `is_feasible` | boolean | **yes** | — | — | Whether the order could actually arrive before the shortage week, given the family's lead time (`ASM-04`). **`NULL` when no order was proposed** — deliberately distinct from `false`, the same "legitimate `NULL` depending on context" pattern as `dim_product.size` and `fct_projected_inventory.weeks_of_cover`. |
| `missing_lead_time` | boolean | no | — | — | True when the product's family has no entry in the lead-time configuration: the shortage is still computed, the order suggestion is not. Reported, never silently defaulted. |
| `computed_at` | timestamptz | no | — | — | |

**What this table is for:** it is what turns a forecast-accuracy number into a business statement.
Comparing each scenario's `proposed_quantity` against the `oracle`'s, for the same SKU and origin,
measures how much a better forecast changes the *purchasing decision* — not just the error metric.
See `docs/FORECAST_EXPERIMENT.md` §7.

---

## 11. Keys and grain, at a glance

| Table | Primary key | Grain in words |
|---|---|---|
| `dim_product` | `product_id` | one SKU |
| `dim_calendar` | `calendar_date` | one date |
| `dim_supplier` | `supplier_id` | one supplier |
| `fct_demand_actual` | `product_id`, `week_start_date` | one SKU, one week, all channels |
| `fct_inventory_snapshot` | `product_id`, `site_id`, `snapshot_date` | one SKU, one site, one weekly snapshot |
| `fct_purchase_order_line` | `order_id`, `product_id` | one product line on one purchase order |
| `fct_capacity` | `site_id`, `family`, `week_start_date` | one family's capacity, one site, one week |
| `fct_projected_inventory` | `planning_origin_date`, `product_id`, `week_start_date` | one SKU, one week, one planning run |
| `fct_forecast_backtest` | `origin_week`, `product_id`, `week_start_date`, `model` | one SKU, one forecasted week, one fold, one model |
| `fct_replenishment_scenario` | `planning_origin_date`, `product_id`, `scenario` | one SKU, one planning run, one scenario |

## 12. Carried over from P1.1 into P1.2

- `dim_product.family` must be constrained to the four known codes (`CHECK` or lookup table — a
  decision for P1.2, not this document).
- `fct_purchase_order_line.status` must be constrained to the six listed values for the same
  reason.
- Every foreign key listed above must be enforced, not just documented — P1.2's acceptance
  criterion is "primary/foreign keys and relevant constraints are defined."
