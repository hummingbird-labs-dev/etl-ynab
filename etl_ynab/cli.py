"""CLI: ``python -m etl_ynab {migrate,sync}``.

Configuration (environment variables):
  WAREHOUSE_DB_URL  postgresql://user:password@host:5432/warehouse  (required)
  YNAB_API_TOKEN    YNAB personal access token                       (sync)
  YNAB_BUDGET_ID    budget UUID or ``last-used``                     (sync, default last-used)
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys

from etl_ynab import db, pipeline

log = logging.getLogger("etl_ynab")


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"missing required environment variable {name}")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="etl_ynab", description="YNAB -> warehouse ETL")
    parser.add_argument("command", choices=("migrate", "sync"), help="sync also applies pending migrations")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    with db.connect(_require("WAREHOUSE_DB_URL")) as conn:
        applied = pipeline.migrate(conn)
        log.info("migrations applied: %s", applied or "none")
        if args.command == "sync":
            result = pipeline.sync_transactions(
                conn, _require("YNAB_API_TOKEN"), os.environ.get("YNAB_BUDGET_ID") or "last-used"
            )
            log.info("sync result: %s", json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
