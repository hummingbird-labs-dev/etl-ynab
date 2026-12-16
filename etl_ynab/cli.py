"""CLI: ``python -m etl_ynab {migrate,sync}``.

Configuration comes from environment variables, with Infisical filling in what is missing
(see ``etl_ynab.config``): WAREHOUSE_DB_URL or WAREHOUSE_DB_HOST/PASSWORD, YNAB_API_TOKEN, YNAB_BUDGET_ID.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys

from etl_ynab import config, db, pipeline

log = logging.getLogger("etl_ynab")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="etl_ynab", description="YNAB -> warehouse ETL")
    parser.add_argument("command", choices=("migrate", "sync"), help="sync also applies pending migrations")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    settings = config.load_settings(need_ynab=args.command == "sync")
    with db.connect(settings.warehouse_db_url) as conn:
        applied = pipeline.migrate(conn)
        log.info("migrations applied: %s", applied or "none")
        if args.command == "sync":
            result = pipeline.sync_transactions(conn, settings.ynab_api_token, settings.ynab_budget_id)
            log.info("sync result: %s", json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
