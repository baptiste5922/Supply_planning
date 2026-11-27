"""Forecast experiment design for Alpiflow demand (P2.2).

This package defines *how* a forecast is evaluated before any model is
built (P2.3): the target stays `units_sold` at the existing
`product_id` x `week_start_date` grain (`docs/DATA_DICTIONARY.md` §4), the
horizon is the 13-week planning horizon already decided in
`docs/BUSINESS_RULES.md` §3, and validation is chronological rolling-origin
backtesting - never a random shuffle of weeks. See
`docs/FORECAST_EXPERIMENT.md` for the full design and its leakage risks.
"""
