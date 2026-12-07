"""Gerenciador de token OAuth2 Client Credentials para Microsoft Graph API."""

from __future__ import annotations

import threading
import time

import httpx

from app.config.settings import Settings
from app.domain.exceptions import IntegrationError


class GraphTokenProvider:
    """Obtém e renova access_token do Microsoft Graph mantendo cache seguro em memória."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._cached_token: str | None = None
        self._expires_at_epoch: float = 0.0

    def get_access_token(self) -> str:
        with self._lock:
            now = time.monotonic()
            if self._cached_token and now < (self._expires_at_epoch - 60):
                return self._cached_token

            if not self._settings.graph_client_secret or self._settings.graph_tenant_id.startswith("00000000"):
                raise IntegrationError(
                    "Credenciais do Microsoft Graph (GRAPH_TENANT_ID/CLIENT_ID/SECRET) não configuradas.",
                    service="microsoft_graph",
                )

            token_url = (
                f"https://login.microsoftonline.com/{self._settings.graph_tenant_id}/oauth2/v2.0/token"
            )
            payload = {
                "client_id": self._settings.graph_client_id,
                "client_secret": self._settings.graph_client_secret,
                "scope": "https://graph.microsoft.com/.default",
                "grant_type": "client_credentials",
            }
            try:
                with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                    resp = client.post(token_url, data=payload)
            except httpx.HTTPError as exc:
                raise IntegrationError(
                    f"Erro de rede ao autenticar no Microsoft Graph: {exc}",
                    service="microsoft_graph",
                ) from exc

            if resp.status_code >= 400:
                raise IntegrationError(
                    f"Falha na autenticação Microsoft Graph (HTTP {resp.status_code}).",
                    http_status=resp.status_code,
                    service="microsoft_graph",
                )

            data = resp.json()
            access_token = data.get("access_token")
            if not access_token:
                raise IntegrationError("Microsoft Graph não retornou access_token.", service="microsoft_graph")

            expires_in = int(data.get("expires_in", 3600))
            self._cached_token = str(access_token)
            self._expires_at_epoch = now + expires_in
            return self._cached_token
