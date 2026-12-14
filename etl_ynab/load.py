"""Idempotent upserts into the ``ynab`` schema."""
from __future__ import annotations

from psycopg2.extras import execute_values

from etl_ynab.transform import SUBTRANSACTION_COLUMNS, TRANSACTION_COLUMNS


def _upsert_sql(table: str, columns: tuple[str, ...]) -> str:
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c != "id")
    return (
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES %s "
        f"ON CONFLICT (id) DO UPDATE SET {updates}, synced_at = now()"
    )


TRANSACTIONS_UPSERT_SQL = _upsert_sql("ynab.transactions", TRANSACTION_COLUMNS)
SUBTRANSACTIONS_UPSERT_SQL = _upsert_sql("ynab.subtransactions", SUBTRANSACTION_COLUMNS)


def upsert_transactions(cur, tx_rows: list[tuple], sub_rows: list[tuple], page_size: int = 500) -> None:
    if tx_rows:
        execute_values(cur, TRANSACTIONS_UPSERT_SQL, tx_rows, page_size=page_size)
    if sub_rows:
        execute_values(cur, SUBTRANSACTIONS_UPSERT_SQL, sub_rows, page_size=page_size)
