"""Runtime configuration: environment variables first, Infisical for anything missing.

Set ``INFISICAL_IDENTITY_ID`` to enable the Infisical lookup (Kubernetes Auth with the pod's
ServiceAccount token). Without it only environment variables are used, which suits local runs.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import quote

from etl_ynab.infisical import SA_TOKEN_PATH, InfisicalClient

DEFAULT_INFISICAL_URL = "http://infisical-infisical-standalone-infisical.platform-services.svc.cluster.local:8080"


@dataclass(frozen=True)
class Settings:
    warehouse_db_url: str
    ynab_api_token: str | None
    ynab_budget_id: str


def _db_url_from_parts(env: Mapping[str, str], password: str) -> str:
    user = env.get("WAREHOUSE_DB_USER", "etl")
    host = env.get("WAREHOUSE_DB_HOST")
    if not host:
        raise SystemExit("missing WAREHOUSE_DB_URL or WAREHOUSE_DB_HOST")
    port = env.get("WAREHOUSE_DB_PORT", "5432")
    name = env.get("WAREHOUSE_DB_NAME", "warehouse")
    return f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}@{host}:{port}/{name}"


def load_settings(
    env: Mapping[str, str] | None = None,
    client: InfisicalClient | None = None,
    need_ynab: bool = True,
) -> Settings:
    env = os.environ if env is None else env
    token = env.get("YNAB_API_TOKEN")
    budget = env.get("YNAB_BUDGET_ID")
    db_url = env.get("WAREHOUSE_DB_URL")
    password = env.get("WAREHOUSE_DB_PASSWORD")

    identity = env.get("INFISICAL_IDENTITY_ID")
    missing_ynab = need_ynab and not (token and budget)
    if identity and (missing_ynab or not (db_url or password)):
        client = client or InfisicalClient(env.get("INFISICAL_URL", DEFAULT_INFISICAL_URL))
        client.login_kubernetes(identity, env.get("INFISICAL_SA_TOKEN_PATH", SA_TOKEN_PATH))
        project = env.get("INFISICAL_PROJECT_SLUG")
        if not project:
            raise SystemExit("INFISICAL_PROJECT_SLUG is required when INFISICAL_IDENTITY_ID is set")
        environment = env.get("INFISICAL_ENVIRONMENT", "prod")
        if missing_ynab:
            path = env.get("INFISICAL_YNAB_PATH", "/applications/etl-ynab")
            secrets = client.get_secrets(project, environment, path)
            token = token or secrets.get("YNAB_API_TOKEN")
            budget = budget or secrets.get("YNAB_BUDGET_ID")
        if not (db_url or password):
            path = env.get("INFISICAL_DB_PATH", "/platform-services/postgres")
            secrets = client.get_secrets(project, environment, path)
            password = secrets.get("WAREHOUSE_DB_PASSWORD")

    if not db_url:
        if not password:
            raise SystemExit("missing WAREHOUSE_DB_URL (or WAREHOUSE_DB_PASSWORD with WAREHOUSE_DB_HOST)")
        db_url = _db_url_from_parts(env, password)
    if need_ynab and not token:
        raise SystemExit("missing YNAB_API_TOKEN")
    return Settings(db_url, token, budget or "last-used")
