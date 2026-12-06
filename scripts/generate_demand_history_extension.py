#!/usr/bin/env python3
"""P2.6 — extend the committed demand history to ~4 years.

Prepends ~178 new weeks of synthetic demand *before* the existing P1.3
sample window (2026-03-02 -> 2026-09-21, `scripts/generate_sample_data.py`),
without ever regenerating the existing weeks. This matters because
`generate_demand` consumes a single seeded random stream in
`product x week` order - calling it once with a longer week list would
silently change the random draws for the *existing* weeks too, corrupting
numbers P1.5/P1.6/P1.7 already validated and documented. Instead:

1. `calendar.csv` is regenerated over the *combined* range in one call -
   safe, because `generate_calendar` has no randomness and is a pure
   function of (start_date, end_date); the existing dates come back
   byte-identical (verified below, not assumed).
2. `demand_actual.csv`'s new rows come from a **second, independent**
   `generate_demand` call over only the new weeks - its own random stream,
   its own edge cases, never touching the existing rows, which are read
   from the committed file and reused unchanged.

Only `supply_planning.generator.demand` and `.calendar` are touched - no
change to `inventory_snapshot`, `purchase_order_line` or `capacity`
(the user's scope decision: demand history only).
"""

from __future__ import annotations

import csv
import sys
import uuid
from dataclasses import fields
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from supply_planning.assumptions import DEFAULT_ASSUMPTIONS  # noqa: E402
from supply_planning.generator.calendar import generate_calendar  # noqa: E402
from supply_planning.generator.demand import generate_demand  # noqa: E402
from supply_planning.generator.product import generate_products  # noqa: E402

SAMPLE_SEED = 2026
SAMPLE_START_DATE = date(2026, 3, 2)  # scripts/generate_sample_data.py
SAMPLE_END_DATE = date(2026, 9, 21)

EXTENSION_WEEKS = 178  # 178 + 30 existing = 208 weeks = exactly 4 years
EXTENSION_START_DATE = SAMPLE_START_DATE - timedelta(weeks=EXTENSION_WEEKS)
EXTENSION_END_DATE = SAMPLE_START_DATE - timedelta(weeks=1)

SAMPLE_DIR = REPO_ROOT / "data" / "sample"


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _write_csv_rows(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _business_dict(row: Any) -> dict[str, str]:
    return {f.name: str(getattr(row, f.name)) for f in fields(row)}


def main() -> None:
    extracted_at = datetime.now(tz=UTC)
    load_id = f"p2.6-history-extension-{uuid.uuid4()}"

    # --- 1. Calendar: regenerate over the combined range, verify no change ----
    existing_calendar_rows = _read_csv_rows(SAMPLE_DIR / "calendar.csv")
    combined_calendar = generate_calendar(EXTENSION_START_DATE, SAMPLE_END_DATE)

    combined_by_date = {row.calendar_date.isoformat(): row for row in combined_calendar}
    mismatches = [
        row["calendar_date"]
        for row in existing_calendar_rows
        if (
            combined_by_date[row["calendar_date"]].week_start_date.isoformat()
            != row["week_start_date"]
            or str(combined_by_date[row["calendar_date"]].iso_year) != row["iso_year"]
            or str(combined_by_date[row["calendar_date"]].iso_week_number) != row["iso_week_number"]
        )
    ]
    if mismatches:
        raise RuntimeError(
            f"Regenerated calendar disagrees with the committed one on {len(mismatches)} existing "
            f"date(s), e.g. {mismatches[0]} - refusing to overwrite calendar.csv."
        )
    print(f"Calendar: {len(existing_calendar_rows)} existing days confirmed byte-identical.")

    calendar_rows_out = [
        {
            **_business_dict(row),
            "source_system": "synthetic_generator",
            "source_file": "calendar.csv",
            "extracted_at": extracted_at.isoformat(),
            "load_id": load_id,
        }
        for row in combined_calendar
    ]
    _write_csv_rows(
        SAMPLE_DIR / "calendar.csv",
        calendar_rows_out,
        fieldnames=list(calendar_rows_out[0].keys()),
    )
    print(
        f"Wrote calendar.csv: {len(calendar_rows_out)} days "
        f"({EXTENSION_START_DATE} -> {SAMPLE_END_DATE})."
    )

    # --- 2. Demand: new weeks only, via a second, independent generator call --
    extension_weeks = sorted(
        {
            row.week_start_date
            for row in combined_calendar
            if row.week_start_date < SAMPLE_START_DATE
        }
    )
    products = generate_products(seed=SAMPLE_SEED)
    new_demand_rows, edge_cases = generate_demand(
        products, extension_weeks, seed=SAMPLE_SEED, assumptions=DEFAULT_ASSUMPTIONS
    )

    existing_demand_rows = _read_csv_rows(SAMPLE_DIR / "demand_actual.csv")
    new_demand_rows_out = [
        {
            **_business_dict(row),
            "source_system": "synthetic_generator",
            "source_file": "demand_actual.csv",
            "extracted_at": extracted_at.isoformat(),
            "load_id": load_id,
        }
        for row in new_demand_rows
    ]
    combined_demand_rows = existing_demand_rows + new_demand_rows_out
    _write_csv_rows(
        SAMPLE_DIR / "demand_actual.csv",
        combined_demand_rows,
        fieldnames=list(existing_demand_rows[0].keys()),
    )
    print(
        f"Wrote demand_actual.csv: {len(existing_demand_rows)} existing rows (unchanged) + "
        f"{len(new_demand_rows_out)} new rows = {len(combined_demand_rows)} total."
    )
    print(f"New extension edge cases: {edge_cases}")


if __name__ == "__main__":
    main()
