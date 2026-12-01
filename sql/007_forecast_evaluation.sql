-- P2.5 — persisted forecast-evaluation outputs: the P2.3 backtest and the
-- P2.4 replenishment-scenario comparison, so a dashboard reads saved results
-- rather than recomputing a live backtest on every page load, and its
-- numbers "reconcile to saved evaluation results" (roadmap P2.5) in the
-- strongest sense - the dashboard query and the notebook that wrote these
-- rows are the same source of truth.
--
-- Both tables are written by `src/supply_planning/forecasting/persistence.py`
-- via the same idempotent `upsert_rows` helper P1.4/P1.5 already use -
-- re-running a notebook overwrites its own rows, never duplicates them.

-- 1. fct_forecast_backtest (P2.3)
--    Grain: one row per (origin_week, product_id, week_start_date, model) -
--    one backtest fold's one forecasted week for one SKU under one model.
--    `lead_week`, `family` and `was_stocked_out` are denormalised from the
--    grain/dim_product/fct_demand_actual for direct dashboard queries,
--    the same "analytics is shaped for a question" pattern as
--    `fct_projected_inventory`'s own denormalised columns.
CREATE TABLE IF NOT EXISTS analytics.fct_forecast_backtest (
    origin_week      DATE NOT NULL REFERENCES analytics.dim_calendar (calendar_date),
    product_id       TEXT NOT NULL REFERENCES analytics.dim_product (product_id),
    week_start_date  DATE NOT NULL REFERENCES analytics.dim_calendar (calendar_date),
    model            TEXT NOT NULL CHECK (
        model IN (
            'naive', 'seasonal_naive', 'holt', 'holt_winters_52', 'holt_winters_4',
            'croston', 'polynomial'
        )
    ),
    -- P2.6 widened this list: seasonal_naive/holt_winters_52 only became valid
    -- once the extended 208-week history gave every fold >= 104 training weeks;
    -- polynomial was added to test the user's P2.5 question empirically. The
    -- bare 'holt_winters' (seasonal_periods=4 only) is superseded by the
    -- explicit holt_winters_4/holt_winters_52 split, not kept as an alias.
    family           TEXT NOT NULL,
    lead_week        INTEGER NOT NULL CHECK (lead_week BETWEEN 1 AND 13),
    was_stocked_out  BOOLEAN NOT NULL,
    actual_units     INTEGER NOT NULL CHECK (actual_units >= 0),
    forecast_units   DOUBLE PRECISION,
    -- Nullable: `holt_winters_forecast` returns NaN rather than raising when
    -- a fold/SKU combination fails to fit (src/supply_planning/forecasting/
    -- models.py) - a real, disclosed property of that model, not an error to
    -- hide by dropping the row.
    computed_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (origin_week, product_id, week_start_date, model),
    CONSTRAINT forecast_units_non_negative_or_null
        CHECK (forecast_units IS NULL OR forecast_units >= 0)
);

-- 2. fct_replenishment_scenario (P2.4)
--    Grain: one row per (planning_origin_date, product_id, scenario) - one
--    scenario's replenishment outcome for one SKU at one planning origin.
--    `oracle` is the perfect-information stand-in P1.5 used before any
--    forecast existed, kept only as an upper-bound reference point - never
--    a usable real-world policy (src/supply_planning/forecasting/scenarios.py).
CREATE TABLE IF NOT EXISTS analytics.fct_replenishment_scenario (
    planning_origin_date DATE NOT NULL REFERENCES analytics.dim_calendar (calendar_date),
    product_id            TEXT NOT NULL REFERENCES analytics.dim_product (product_id),
    scenario                TEXT NOT NULL CHECK (
        scenario IN ('oracle', 'naive', 'seasonal_naive', 'holt_winters_52', 'croston')
    ),
    -- P2.6 widened this list to match the P2.3 re-run's winning models
    -- (seasonal_naive, holt_winters_52), dropping 'holt' - it lost on every
    -- metric in both the original and re-run P2.3 comparison, so it was not
    -- carried into the replenishment-scenario comparison again.
    family                   TEXT NOT NULL,
    has_shortage              BOOLEAN NOT NULL,
    shortage_week              INTEGER CHECK (shortage_week IS NULL OR shortage_week BETWEEN 1 AND 13),
    shortage_units               INTEGER NOT NULL CHECK (shortage_units >= 0),
    proposed_quantity              INTEGER NOT NULL CHECK (proposed_quantity >= 0),
    is_feasible                      BOOLEAN,
    -- NULL when no order was proposed (no shortage) - distinct from `false`,
    -- the same "legitimate NULL depending on context" pattern used elsewhere
    -- in this schema (e.g. dim_product.size, fct_projected_inventory.weeks_of_cover).
    missing_lead_time                 BOOLEAN NOT NULL,
    computed_at                         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (planning_origin_date, product_id, scenario)
);
