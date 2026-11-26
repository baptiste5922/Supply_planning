"""Exploratory data analysis for the Alpiflow Control Tower (P2.1).

Questions asked of the existing `analytics.fct_demand_actual` grain
(`product_id` x `week_start_date`, decided in P1.1) before any forecast is
built on top of it: duplicates, missing SKU-weeks, zero-demand runs,
stockout censoring and outliers. No new table, grain or aggregation is
introduced here - this package only reads `analytics` and answers
questions about it (`docs/ARCHITECTURE.md` §3, "analytics is shaped for a
question, not a new source of truth").
"""
