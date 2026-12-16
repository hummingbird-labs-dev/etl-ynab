"""Minimal Infisical client: Kubernetes Auth login and folder reads over the REST API.

Uses ``requests`` (already a dependency) instead of the Infisical SDK, which would pull in boto3 and
friends for two endpoints.
"""
from __future__ import annotations

from pathlib import Path

import requests

from etl_ynab.http import DEFAULT_TIMEOUT, build_session

SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"


class InfisicalError(RuntimeError):
    pass


class InfisicalClient:
    def __init__(self, base_url: str, session: requests.Session | None = None):
        self.base_url = base_url.rstrip("/")
        self.session = session or build_session()
        self._headers: dict[str, str] = {}

    def login_kubernetes(self, identity_id: str, token_path: str = SA_TOKEN_PATH) -> None:
        """Exchange the pod's ServiceAccount JWT for a short-lived Infisical access token."""
        jwt = Path(token_path).read_text().strip()
        # POST is not retried by the shared session, so a failed login surfaces immediately
        resp = self.session.post(
            f"{self.base_url}/api/v1/auth/kubernetes-auth/login",
            json={"identityId": identity_id, "jwt": jwt},
            timeout=DEFAULT_TIMEOUT,
        )
        if not resp.ok:
            raise InfisicalError(f"infisical kubernetes login failed: HTTP {resp.status_code}")
        self._headers = {"Authorization": f"Bearer {resp.json()['accessToken']}"}

    def get_secrets(self, project_slug: str, environment: str, secret_path: str) -> dict[str, str]:
        """Return ``{key: value}`` for every secret directly in the folder."""
        resp = self.session.get(
            f"{self.base_url}/api/v3/secrets/raw",
            params={
                "workspaceSlug": project_slug,
                "environment": environment,
                "secretPath": secret_path,
                "include_imports": "false",
            },
            headers=self._headers,
            timeout=DEFAULT_TIMEOUT,
        )
        if not resp.ok:
            raise InfisicalError(f"infisical read of {secret_path} failed: HTTP {resp.status_code}")
        return {s["secretKey"]: s["secretValue"] for s in resp.json().get("secrets", [])}
