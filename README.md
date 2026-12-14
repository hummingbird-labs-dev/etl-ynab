# etl-ynab (retired)

The YNAB transactions pipeline now lives in [airflow-dags](https://github.com/hummingbird-labs-dev/airflow-dags) (`pipelines/ynab/`, DAG `ynab_transactions`), run by Airflow with incremental delta sync into the `warehouse` database. This repo is kept only as a pointer; the earlier standalone skeleton is in the git history of nothing and was superseded.
