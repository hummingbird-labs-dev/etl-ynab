# etl-ynab

YNAB transactions → Postgres `warehouse` database (`ynab` schema). Packaged as a container image and run daily by Airflow (DAG `ynab_transactions` in [airflow-dags](https://github.com/hummingbird-labs-dev/airflow-dags)) as a `KubernetesPodOperator` task in the `jobs` namespace.

## Deployment

CI (main) builds and pushes the image, then applies `deploy/infisical-static-secret.yaml` into the `jobs` namespace. It syncs `/applications/etl-ynab` into Secret `etl-ynab`, which the DAG loads together with the shared `warehouse-db` Secret (owned by the platform repo).

## CLI

```bash
python -m etl_ynab migrate   # apply pending SQL migrations (etl_ynab/sql/*.sql)
python -m etl_ynab sync      # migrate, then incremental sync
```

Configuration is read from environment variables; anything missing is fetched from Infisical when `INFISICAL_IDENTITY_ID` is set (Kubernetes Auth with the pod's ServiceAccount token, REST API, no SDK).

| Env var | Purpose |
| --- | --- |
| `WAREHOUSE_DB_URL` | Full `postgresql://...` URL; overrides the parts below (local runs) |
| `WAREHOUSE_DB_HOST`, `_PORT` (5432), `_NAME` (warehouse), `_USER` (etl) | Non-secret connection parts |
| `WAREHOUSE_DB_PASSWORD` | Password; from Infisical `/platform-services/postgres` if unset |
| `YNAB_API_TOKEN`, `YNAB_BUDGET_ID` (default `last-used`) | From Infisical `/applications/etl-ynab` if unset |
| `INFISICAL_IDENTITY_ID`, `INFISICAL_PROJECT_SLUG` | Enable the Infisical lookup (machine identity, Kubernetes Auth) |
| `INFISICAL_URL`, `INFISICAL_ENVIRONMENT` (prod), `INFISICAL_YNAB_PATH`, `INFISICAL_DB_PATH` | Optional overrides; URL defaults to the in-cluster service |

`sync` uses YNAB delta requests (`last_knowledge_of_server`). Upserts into `ynab.transactions` / `ynab.subtransactions` (amounts in milliunits, deletions kept as `deleted = true`) and the new `server_knowledge` (in `etl.sync_state`) commit in one transaction, so runs are incremental and idempotent. Full reload: `DELETE FROM etl.sync_state WHERE pipeline = 'ynab';`.

## Development

```bash
pip install -e ".[dev]" && ruff check . && pytest
```

## Image

CI (`.github/workflows/ci.yml`) runs lint and tests on GitHub-hosted runners, then builds on the in-cluster `arc-runner-set`. Pull requests build only; pushes to `main` push `registry.lan.hummingbirdlabs.dev/etl-ynab` tagged `1.0.<run_number>`, `sha-<commit>` and `latest`. Airflow pins a tag in the DAG file (see airflow-dags README).
