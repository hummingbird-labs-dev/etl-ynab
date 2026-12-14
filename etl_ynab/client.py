"""YNAB API client: delta (server_knowledge) transaction fetch."""
from __future__ import annotations

import requests

from etl_ynab.http import DEFAULT_TIMEOUT, build_session

BASE_URL = "https://api.ynab.com/v1"


def fetch_transactions(
    token: str,
    budget_id: str,
    last_knowledge: int | None = None,
    session: requests.Session | None = None,
    base_url: str = BASE_URL,
) -> tuple[list[dict], int]:
    """Return ``(transactions, server_knowledge)``.

    With ``last_knowledge`` set, YNAB returns only entities changed since then,
    including deleted ones (``deleted: true``). Without it, the full history.
    """
    session = session or build_session()
    params = {}
    if last_knowledge is not None:
        params["last_knowledge_of_server"] = last_knowledge
    resp = session.get(
        f"{base_url}/budgets/{budget_id}/transactions",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=DEFAULT_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()["data"]
    return data["transactions"], int(data["server_knowledge"])
