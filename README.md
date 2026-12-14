# etl-ynab (retired)

The YNAB transactions pipeline now lives in [airflow-dags](https://github.com/hummingbird-labs-dev/airflow-dags) (`pipelines/ynab/`, DAG `ynab_transactions`). It runs in Airflow with incremental delta sync into the `warehouse` database. This repo only remains as a pointer.
