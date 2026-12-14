"""YNAB transactions sync: extract (delta) -> transform -> load, state committed atomically."""
from __future__ import annotations

from pathlib import Path

from etl_ynab.client import fetch_transactions
from etl_ynab.db import apply_migrations, get_state, set_state
from etl_ynab.load import upsert_transactions
from etl_ynab.transform import transform

PIPELINE = "ynab"
STATE_KEY = "transactions_server_knowledge"
MIGRATIONS_DIR = Path(__file__).parent / "sql"


def migrate(conn) -> list[str]:
    return apply_migrations(conn, PIPELINE, MIGRATIONS_DIR)


def sync_transactions(conn, token: str, budget_id: str, fetch=fetch_transactions) -> dict:
    """Fetch changes since the stored server_knowledge and upsert them.

    Upserts and the new server_knowledge are written in the caller's single
    transaction, so a failure never advances the cursor past unloaded data and a
    re-run simply re-fetches the same delta (upserts are idempotent).
    """
    with conn.cursor() as cur:
        state_key = f"{STATE_KEY}:{budget_id}"
        stored = get_state(cur, PIPELINE, state_key)
        last_knowledge = int(stored) if stored is not None else None
        transactions, server_knowledge = fetch(token, budget_id, last_knowledge)
        tx_rows, sub_rows = transform(budget_id, transactions)
        upsert_transactions(cur, tx_rows, sub_rows)
        set_state(cur, PIPELINE, state_key, str(server_knowledge))
    return {
        "transactions": len(tx_rows),
        "subtransactions": len(sub_rows),
        "previous_server_knowledge": last_knowledge,
        "server_knowledge": server_knowledge,
    }
