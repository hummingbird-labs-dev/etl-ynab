# etl-ynab

YNAB transactions → Postgres `warehouse` database (`ynab` schema). Packaged as a container image and run daily by Airflow (DAG `ynab_transactions` in [airflow-dags](https://github.com/hummingbird-labs-dev/airflow-dags)) as a `KubernetesPodOperator` task in the `jobs` namespace.

## CLI

```bash
python -m etl_ynab migrate   # apply pending SQL migrations (etl_ynab/sql/*.sql)
python -m etl_ynab sync      # migrate, then incremental sync
```

| Env var | Purpose |
| --- | --- |
| `WAREHOUSE_DB_URL` | `postgresql://etl:<password>@<host>:5432/warehouse` (required) |
| `YNAB_API_TOKEN` | YNAB personal access token (sync) |
| `YNAB_BUDGET_ID` | Budget UUID or `last-used` (default) |

`sync` uses YNAB delta requests (`last_knowledge_of_server`). Upserts into `ynab.transactions` / `ynab.subtransactions` (amounts in milliunits, deletions kept as `deleted = true`) and the new `server_knowledge` (in `etl.sync_state`) commit in one transaction, so runs are incremental and idempotent. Full reload: `DELETE FROM etl.sync_state WHERE pipeline = 'ynab';`.

## Development

```bash
pip install -e ".[dev]" && ruff check . && pytest
```

## Image

CI (`.github/workflows/ci.yml`) runs lint and tests on GitHub-hosted runners, then builds on the in-cluster `arc-runner-set`. Pull requests build only; pushes to `main` push `registry.lan.hummingbirdlabs.dev/etl-ynab` tagged `1.0.<run_number>`, `sha-<commit>` and `latest`. Airflow pins a tag in the DAG file (see airflow-dags README).
