"""Generic idempotent writer for `clean` and `analytics` (same mechanics, only
the schema name differs - docs/ARCHITECTURE.md §3).

`docs/ARCHITECTURE.md` §5: "Idempotent loads. Re-running an ingestion must not
duplicate rows... the duplicate is rejected by a constraint, not by a
convention." `clean`/`analytics` tables have a real primary key, so re-running
the same load with `INSERT ... ON CONFLICT DO UPDATE` is safe: a re-run
overwrites each row with the same values, no duplicate row is created.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

# Postgres' wire protocol caps a single statement at 65535 bound parameters
# (`OperationalError: number of parameters must be between 0 and 65535`).
# P1.4/P1.5's own row counts never came close, so this never mattered until
# P2.5's backtest table (31,200 rows x 10 columns). Batching by row count
# keeps every caller - old and new - safely under that limit regardless of
# column count, rather than requiring each caller to compute its own chunk
# size.
_MAX_ROWS_PER_STATEMENT = 1000


def upsert_rows(
    engine: Engine,
    *,
    schema: str,
    table_name: str,
    rows: list[dict[str, Any]],
    primary_key: tuple[str, ...],
) -> int:
    if not rows:
        return 0

    metadata = MetaData()
    table = Table(table_name, metadata, autoload_with=engine, schema=schema)

    with engine.begin() as conn:
        for start in range(0, len(rows), _MAX_ROWS_PER_STATEMENT):
            batch = rows[start : start + _MAX_ROWS_PER_STATEMENT]
            insert_stmt = pg_insert(table).values(batch)
            update_columns = {
                column.name: insert_stmt.excluded[column.name]
                for column in table.columns
                if column.name not in primary_key
            }
            stmt = insert_stmt.on_conflict_do_update(
                index_elements=list(primary_key), set_=update_columns
            )
            conn.execute(stmt)
    return len(rows)
