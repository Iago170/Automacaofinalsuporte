"""Gerenciador de autenticação OAuth2 para Salesforce (Client Credentials e JWT Bearer)."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import jwt

from app.config.settings import Settings
from app.domain.exceptions import IntegrationError


@dataclass(slots=True)
class SalesforceAuthToken:
    access_token: str
    instance_url: str


class SalesforceTokenProvider:
    """Autenticação server-to-server pré-pronta para Connected App / External Client App."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._cached: SalesforceAuthToken | None = None
        self._expires_at_epoch: float = 0.0

    def get_token(self) -> SalesforceAuthToken:
        with self._lock:
            now = time.monotonic()
            if self._cached and now < (self._expires_at_epoch - 60):
                return self._cached

            self._validate_credentials_present()
            payload = self._build_token_payload()
            token_url = f"{self._settings.salesforce_login_url.rstrip('/')}/services/oauth2/token"

            try:
                with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                    resp = client.post(token_url, data=payload)
            except httpx.HTTPError as exc:
                raise IntegrationError(
                    f"Erro de rede ao autenticar no Salesforce: {exc}",
                    service="salesforce",
                ) from exc

            if resp.status_code >= 400:
                raise IntegrationError(
                    f"Falha na autenticação OAuth2 Salesforce (HTTP {resp.status_code}).",
                    http_status=resp.status_code,
                    service="salesforce",
                )

            data = resp.json()
            access_token = str(data.get("access_token") or "")
            instance_url = str(
                data.get("instance_url") or self._settings.salesforce_instance_url or ""
            ).rstrip("/")
            if not access_token or not instance_url:
                raise IntegrationError(
                    "Salesforce não retornou access_token ou instance_url válidos.",
                    service="salesforce",
                )

            self._cached = SalesforceAuthToken(access_token=access_token, instance_url=instance_url)
            self._expires_at_epoch = now + 3300
            return self._cached

    def _validate_credentials_present(self) -> None:
        if not self._settings.salesforce_client_id:
            raise IntegrationError(
                "SALESFORCE_CLIENT_ID não configurado para modo live.",
                service="salesforce",
            )
        if self._settings.salesforce_auth_flow == "client_credentials":
            if not self._settings.salesforce_client_secret:
                raise IntegrationError(
                    "SALESFORCE_CLIENT_SECRET obrigatório para client_credentials.",
                    service="salesforce",
                )
        elif not self._settings.salesforce_username or not self._settings.salesforce_private_key_path:
            raise IntegrationError(
                "SALESFORCE_USERNAME e SALESFORCE_PRIVATE_KEY_PATH obrigatórios para jwt_bearer.",
                service="salesforce",
            )

    def _build_token_payload(self) -> dict[str, str]:
        if self._settings.salesforce_auth_flow == "client_credentials":
            return {
                "grant_type": "client_credentials",
                "client_id": self._settings.salesforce_client_id,
                "client_secret": self._settings.salesforce_client_secret,
            }

        key_path = Path(self._settings.salesforce_private_key_path)
        if not key_path.exists():
            raise IntegrationError(
                f"Chave privada JWT do Salesforce não encontrada: {key_path}",
                service="salesforce",
            )
        private_key = key_path.read_text(encoding="utf-8")
        now_unix = int(time.time())
        assertion = jwt.encode(
            {
                "iss": self._settings.salesforce_client_id,
                "sub": self._settings.salesforce_username,
                "aud": self._settings.salesforce_login_url.rstrip("/"),
                "exp": now_unix + 180,
            },
            private_key,
            algorithm="RS256",
        )
        return {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        }
