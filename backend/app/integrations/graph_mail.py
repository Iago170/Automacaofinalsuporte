"""Envio do Relatório Diário e alertas internos via Microsoft Graph Mail API."""

from __future__ import annotations

import time
import uuid

import httpx

from app.config.constants import GRAPH_RETRYABLE_STATUS_CODES, WRITEBACK_BASE_BACKOFF_SECONDS
from app.config.logging import get_logger
from app.config.settings import Settings
from app.domain.exceptions import IntegrationError
from app.integrations.graph_auth import GraphTokenProvider

_logger = get_logger(__name__)


class GraphMailClient:
    """Envia e-mails internos via POST /users/{sender}/sendMail (Mail.Send restrito)."""

    def __init__(self, settings: Settings, token_provider: GraphTokenProvider) -> None:
        self._settings = settings
        self._token_provider = token_provider

    def send_html_mail(
        self,
        *,
        to_email: str,
        cc_emails: list[str],
        subject: str,
        html_body: str,
    ) -> str:
        if self._settings.graph_mail_mode == "log_only":
            fake_id = f"GRAPH-LOG-ONLY-{uuid.uuid4().hex[:12]}"
            _logger.info(
                "graph_mail_log_only_sent",
                to_email=to_email,
                cc_count=len(cc_emails),
                subject=subject,
                message_id=fake_id,
            )
            return fake_id

        sender = self._settings.graph_mail_sender_upn.strip()
        if not sender:
            raise IntegrationError("GRAPH_MAIL_SENDER_UPN não configurado.", service="microsoft_graph_mail")

        url = f"https://graph.microsoft.com/v1.0/users/{sender}/sendMail"
        payload = {
            "message": {
                "subject": subject,
                "body": {"contentType": "HTML", "content": html_body},
                "toRecipients": [{"emailAddress": {"address": to_email}}],
                "ccRecipients": [{"emailAddress": {"address": addr}} for addr in cc_emails if addr.strip()],
            },
            "saveToSentItems": True,
        }

        last_exc: Exception | None = None
        for attempt in range(1, 4):
            token = self._token_provider.get_access_token()
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            try:
                with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                    resp = client.post(url, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                last_exc = exc
                time.sleep(WRITEBACK_BASE_BACKOFF_SECONDS * attempt)
                continue

            if resp.status_code in (200, 202):
                request_id = resp.headers.get("request-id") or f"GRAPH-{uuid.uuid4().hex[:12]}"
                return request_id

            if resp.status_code in GRAPH_RETRYABLE_STATUS_CODES and attempt < 3:
                retry_after = float(resp.headers.get("Retry-After", WRITEBACK_BASE_BACKOFF_SECONDS * attempt))
                time.sleep(min(retry_after, 5.0))
                continue

            raise IntegrationError(
                f"Falha ao enviar Relatório Diário via Microsoft Graph Mail (HTTP {resp.status_code}).",
                http_status=resp.status_code,
                service="microsoft_graph_mail",
            )

        raise IntegrationError(
            f"Falha de rede no Microsoft Graph Mail após retentativas: {last_exc}",
            service="microsoft_graph_mail",
        )

    def health_check(self) -> tuple[str, str]:
        if self._settings.graph_mail_mode == "log_only":
            return "STUB", f"Modo log_only ativo (remetente {self._settings.graph_mail_sender_upn})"
        try:
            self._token_provider.get_access_token()
            return "OK", f"Graph Mail pronto ({self._settings.graph_mail_sender_upn})"
        except IntegrationError as exc:
            return "ERROR", str(exc)
