"""Unit tests for transform, upsert SQL, delta/state logic and migrations (no DB needed)."""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from etl_ynab import db, load, pipeline
from etl_ynab.transform import SUBTRANSACTION_COLUMNS, TRANSACTION_COLUMNS, transform

TX = {
    "id": "t1", "account_id": "a1", "account_name": "Checking", "date": "2026-01-02",
    "amount": -12340, "memo": "lunch", "cleared": "cleared", "approved": True,
    "payee_id": "p1", "payee_name": "Cafe", "category_id": "c1", "category_name": "Food",
    "deleted": False,
    "subtransactions": [{"id": "s1", "amount": -5000, "memo": None, "deleted": False}],
}


def test_transform_maps_columns_and_flattens_subtransactions():
    tx_rows, sub_rows = transform("b1", [TX])
    assert len(tx_rows[0]) == len(TRANSACTION_COLUMNS)
    row = dict(zip(TRANSACTION_COLUMNS, tx_rows[0], strict=True))
    assert row["budget_id"] == "b1" and row["amount"] == -12340 and row["deleted"] is False
    assert '"id": "t1"' in row["raw"]
    assert len(sub_rows[0]) == len(SUBTRANSACTION_COLUMNS)
    assert dict(zip(SUBTRANSACTION_COLUMNS, sub_rows[0], strict=True))["transaction_id"] == "t1"


def test_transform_defaults_for_sparse_and_deleted():
    tx_rows, sub_rows = transform("b1", [{"id": "t2", "deleted": True}])
    row = dict(zip(TRANSACTION_COLUMNS, tx_rows[0], strict=True))
    assert row["deleted"] is True and row["approved"] is False and row["amount"] is None
    assert sub_rows == []


def test_upsert_sql_is_conflict_safe():
    assert "ON CONFLICT (id) DO UPDATE" in load.TRANSACTIONS_UPSERT_SQL
    assert "synced_at = now()" in load.TRANSACTIONS_UPSERT_SQL
    assert "id = EXCLUDED.id" not in load.TRANSACTIONS_UPSERT_SQL


def _conn(stored):
    cur = MagicMock()
    cur.fetchone.return_value = (stored,) if stored is not None else None
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur
    return conn, cur


def test_first_run_is_full_fetch_then_stores_knowledge():
    conn, cur = _conn(None)
    fetch = MagicMock(return_value=([TX], 42))
    with patch.object(pipeline, "upsert_transactions") as up:
        result = pipeline.sync_transactions(conn, "tok", "b1", fetch=fetch)
    fetch.assert_called_once_with("tok", "b1", None)
    up.assert_called_once()
    assert result["server_knowledge"] == 42 and result["transactions"] == 1
    last_sql, last_args = cur.execute.call_args[0]
    assert "etl.sync_state" in last_sql and last_args == ("ynab", "transactions_server_knowledge:b1", "42")


def test_later_run_passes_stored_knowledge():
    conn, _ = _conn("42")
    fetch = MagicMock(return_value=([], 50))
    with patch.object(pipeline, "upsert_transactions"):
        result = pipeline.sync_transactions(conn, "tok", "b1", fetch=fetch)
    fetch.assert_called_once_with("tok", "b1", 42)
    assert result["previous_server_knowledge"] == 42


def test_failed_load_does_not_advance_state():
    conn, cur = _conn("42")
    fetch = MagicMock(return_value=([TX], 50))
    with patch.object(pipeline, "upsert_transactions", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            pipeline.sync_transactions(conn, "tok", "b1", fetch=fetch)
    assert not any("INSERT INTO etl.sync_state" in c[0][0] for c in cur.execute.call_args_list)


def test_apply_migrations_skips_applied(tmp_path: Path):
    (tmp_path / "001_a.sql").write_text("SELECT 1;")
    (tmp_path / "002_b.sql").write_text("SELECT 2;")
    conn, cur = _conn(None)
    cur.fetchall.return_value = [("001_a.sql",)]
    assert db.apply_migrations(conn, "ynab", tmp_path) == ["002_b.sql"]


def test_client_sends_delta_param():
    from etl_ynab.client import fetch_transactions

    session = MagicMock()
    session.get.return_value.json.return_value = {"data": {"transactions": [TX], "server_knowledge": 7}}
    txs, sk = fetch_transactions("tok", "b1", last_knowledge=3, session=session)
    assert sk == 7 and txs == [TX]
    kwargs = session.get.call_args.kwargs
    assert kwargs["params"] == {"last_knowledge_of_server": 3}
    assert kwargs["headers"]["Authorization"] == "Bearer tok"


def test_cli_requires_warehouse_url(monkeypatch):
    from etl_ynab.cli import main

    monkeypatch.delenv("WAREHOUSE_DB_URL", raising=False)
    with pytest.raises(SystemExit, match="WAREHOUSE_DB_URL"):
        main(["sync"])


def test_cli_sync_runs_migrate_then_sync(monkeypatch):
    from etl_ynab import cli

    monkeypatch.setenv("WAREHOUSE_DB_URL", "postgresql://u:p@h/db")
    monkeypatch.setenv("YNAB_API_TOKEN", "tok")
    monkeypatch.delenv("YNAB_BUDGET_ID", raising=False)
    conn = MagicMock()
    with patch.object(cli.db, "connect") as connect, \
         patch.object(cli.pipeline, "migrate", return_value=[]) as mig, \
         patch.object(cli.pipeline, "sync_transactions", return_value={}) as sync:
        connect.return_value.__enter__.return_value = conn
        assert cli.main(["sync"]) == 0
    mig.assert_called_once_with(conn)
    sync.assert_called_once_with(conn, "tok", "last-used")


class FakeInfisical:
    def __init__(self):
        self.calls = []

    def login_kubernetes(self, identity_id, token_path):
        self.calls.append(("login", identity_id))

    def get_secrets(self, project, environment, path):
        self.calls.append(("get", project, environment, path))
        return {
            "/applications/etl-ynab": {"YNAB_API_TOKEN": "tok", "YNAB_BUDGET_ID": "bud"},
            "/platform-services/postgres": {"WAREHOUSE_DB_PASSWORD": "p@ss/word"},
        }[path]


INFISICAL_ENV = {
    "INFISICAL_IDENTITY_ID": "id1",
    "INFISICAL_PROJECT_SLUG": "proj",
    "WAREHOUSE_DB_HOST": "db.example",
}


def test_settings_from_infisical_builds_url_with_escaped_password():
    from etl_ynab import config

    fake = FakeInfisical()
    s = config.load_settings(INFISICAL_ENV, client=fake)
    assert s.warehouse_db_url == "postgresql://etl:p%40ss%2Fword@db.example:5432/warehouse"
    assert (s.ynab_api_token, s.ynab_budget_id) == ("tok", "bud")
    assert fake.calls[0] == ("login", "id1")


def test_env_vars_win_and_skip_infisical():
    from etl_ynab import config

    fake = FakeInfisical()
    env = {**INFISICAL_ENV, "YNAB_API_TOKEN": "t", "WAREHOUSE_DB_URL": "postgresql://u:p@h/warehouse"}
    s = config.load_settings(env, client=fake, need_ynab=True)
    assert s.warehouse_db_url == "postgresql://u:p@h/warehouse" and s.ynab_api_token == "t"
    assert [c[3] for c in fake.calls if c[0] == "get"] == ["/applications/etl-ynab"]
    assert s.ynab_budget_id == "bud"


def test_migrate_does_not_need_ynab_secrets_and_missing_values_fail():
    from etl_ynab import config

    fake = FakeInfisical()
    s = config.load_settings(INFISICAL_ENV, client=fake, need_ynab=False)
    assert s.ynab_api_token is None
    assert [c[3] for c in fake.calls if c[0] == "get"] == ["/platform-services/postgres"]
    with pytest.raises(SystemExit):
        config.load_settings({"WAREHOUSE_DB_URL": "postgresql://u:p@h/w"})


def test_infisical_client_login_and_read(tmp_path):
    from etl_ynab.infisical import InfisicalClient, InfisicalError

    jwt = tmp_path / "token"
    jwt.write_text("sa-jwt\n")
    session = MagicMock()
    session.post.return_value = MagicMock(ok=True, json=lambda: {"accessToken": "at"})
    body = {"secrets": [{"secretKey": "K", "secretValue": "V"}]}
    session.get.return_value = MagicMock(ok=True, json=lambda: body)
    c = InfisicalClient("http://inf:8080/", session=session)
    c.login_kubernetes("id1", str(jwt))
    assert session.post.call_args.kwargs["json"] == {"identityId": "id1", "jwt": "sa-jwt"}
    assert c.get_secrets("proj", "prod", "/a") == {"K": "V"}
    assert session.get.call_args.kwargs["headers"] == {"Authorization": "Bearer at"}
    session.get.return_value = MagicMock(ok=False, status_code=403)
    with pytest.raises(InfisicalError):
        c.get_secrets("proj", "prod", "/a")
