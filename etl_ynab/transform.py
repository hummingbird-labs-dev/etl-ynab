"""Pure transform: YNAB API transactions -> warehouse rows."""
from __future__ import annotations

import json

TRANSACTION_COLUMNS = (
    "id", "budget_id", "account_id", "account_name", "date", "amount", "memo",
    "cleared", "approved", "flag_color", "payee_id", "payee_name", "category_id",
    "category_name", "transfer_account_id", "import_id", "deleted", "raw",
)
SUBTRANSACTION_COLUMNS = (
    "id", "transaction_id", "budget_id", "amount", "memo", "payee_id",
    "category_id", "transfer_account_id", "deleted",
)


def transform(budget_id: str, transactions: list[dict]) -> tuple[list[tuple], list[tuple]]:
    """Return ``(transaction_rows, subtransaction_rows)`` as tuples in column order.

    Amounts stay in YNAB milliunits (integers) to avoid float drift.
    """
    tx_rows: list[tuple] = []
    sub_rows: list[tuple] = []
    for tx in transactions:
        tx_rows.append((
            tx["id"], budget_id, tx.get("account_id"), tx.get("account_name"),
            tx.get("date"), tx.get("amount"), tx.get("memo"), tx.get("cleared"),
            bool(tx.get("approved", False)), tx.get("flag_color"), tx.get("payee_id"),
            tx.get("payee_name"), tx.get("category_id"), tx.get("category_name"),
            tx.get("transfer_account_id"), tx.get("import_id"),
            bool(tx.get("deleted", False)), json.dumps(tx, sort_keys=True),
        ))
        for sub in tx.get("subtransactions") or []:
            sub_rows.append((
                sub["id"], tx["id"], budget_id, sub.get("amount"), sub.get("memo"),
                sub.get("payee_id"), sub.get("category_id"),
                sub.get("transfer_account_id"), bool(sub.get("deleted", False)),
            ))
    return tx_rows, sub_rows
