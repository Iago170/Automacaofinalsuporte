"""Conector REST Salesforce pré-pronto: consulta cadastral SOQL e envio de e-mail ao cliente."""

from __future__ import annotations

import re
import time
import uuid

import httpx

from app.config.constants import (
    SALESFORCE_RETRYABLE_STATUS_CODES,
    SOQL_BATCH_SIZE,
    WRITEBACK_BASE_BACKOFF_SECONDS,
)
from app.config.settings import Settings
from app.domain.exceptions import IntegrationError
from app.integrations.protocols import EmailSendRequest, EmailSendResult
from app.integrations.salesforce_auth import SalesforceTokenProvider
from app.parsers.cnpj import format_cnpj, normalize_cnpj
from app.rules.contract import SalesforceContactEvidence

_SAFE_FIELD_RE = re.compile(r"^[A-Za-z0-9_.]+$")


class SalesforceClient:
    """Cliente de produção para Salesforce REST API (SOQL + actions/standard/emailSimple)."""

    def __init__(self, settings: Settings, token_provider: SalesforceTokenProvider) -> None:
        self._settings = settings
        self._token_provider = token_provider

    @property
    def mode_name(self) -> str:
        return "live"

    def fetch_contacts_by_cnpjs(self, cnpjs: list[str]) -> dict[str, SalesforceContactEvidence]:
        """Busca Account/Contact no Salesforce em lotes seguros sem risco de SOQL Injection."""
        cnpj_field = self._settings.salesforce_cnpj_field.strip()
        if not _SAFE_FIELD_RE.match(cnpj_field):
            raise IntegrationError("SALESFORCE_CNPJ_FIELD contém caracteres inválidos.", service="salesforce")

        normalized_unique = sorted({c for raw in cnpjs if (c := normalize_cnpj(raw)) is not None})
        results: dict[str, SalesforceContactEvidence] = {}
        if not normalized_unique:
            return results

        for start in range(0, len(normalized_unique), SOQL_BATCH_SIZE):
            chunk = normalized_unique[start : start + SOQL_BATCH_SIZE]
            candidates = sorted({c for c in chunk} | {format_cnpj(c) for c in chunk})
            in_clause = ",".join(f"'{val}'" for val in candidates)
            soql = (
                f"SELECT Id, Name, {cnpj_field}, "
                f"(SELECT Id, Name, Email FROM Contacts WHERE Email != null ORDER BY LastModifiedDate DESC LIMIT 1) "
                f"FROM Account WHERE {cnpj_field} IN ({in_clause})"
            )
            records = self._execute_soql(soql)
            for rec in records:
                cnpj_norm = normalize_cnpj(rec.get(cnpj_field))
                if not cnpj_norm:
                    continue
                contacts = (rec.get("Contacts") or {}).get("records") or []
                first_contact = contacts[0] if contacts else {}
                results[cnpj_norm] = SalesforceContactEvidence(
                    encontrado_no_salesforce=True,
                    account_id=rec.get("Id"),
                    contact_name=first_contact.get("Name") or rec.get("Name"),
                    contact_email=first_contact.get("Email"),
                    extra_fields={"account_name": rec.get("Name")},
                )
        return results

    def _execute_soql(self, soql: str) -> list[dict]:
        auth = self._token_provider.get_token()
        url = f"{auth.instance_url}/services/data/{self._settings.salesforce_api_version}/query"
        headers = {"Authorization": f"Bearer {auth.access_token}"}
        try:
            with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                resp = client.get(url, params={"q": soql}, headers=headers)
        except httpx.HTTPError as exc:
            raise IntegrationError(f"Erro de rede ao consultar SOQL Salesforce: {exc}", service="salesforce") from exc

        if resp.status_code >= 400:
            raise IntegrationError(
                f"Falha na consulta SOQL Salesforce (HTTP {resp.status_code}).",
                http_status=resp.status_code,
                service="salesforce",
            )
        return list((resp.json() or {}).get("records") or [])

    def send_handoff_email(self, request: EmailSendRequest) -> EmailSendResult:
        """Envia e-mail ao cliente usando a ação padrão emailSimple da API REST do Salesforce."""
        auth = self._token_provider.get_token()
        url = (
            f"{auth.instance_url}/services/data/{self._settings.salesforce_api_version}"
            "/actions/standard/emailSimple"
        )
        input_item: dict[str, object] = {
            "emailAddresses": request.recipient_email,
            "emailSubject": request.subject,
            "emailBody": request.html_body,
            "sendRichBody": True,
        }
        if self._settings.salesforce_email_sender_address:
            input_item["senderAddress"] = self._settings.salesforce_email_sender_address

        payload = {"inputs": [input_item]}

        last_exc: Exception | None = None
        for attempt in range(1, 4):
            auth = self._token_provider.get_token()
            headers = {"Authorization": f"Bearer {auth.access_token}", "Content-Type": "application/json"}
            try:
                with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                    resp = client.post(url, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                last_exc = exc
                time.sleep(WRITEBACK_BASE_BACKOFF_SECONDS * attempt)
                continue

            if resp.status_code in (200, 201):
                body = resp.json()
                first = body[0] if isinstance(body, list) and body else {}
                if first.get("isSuccess") is False:
                    errors = first.get("errors") or []
                    raise IntegrationError(
                        f"Salesforce emailSimple rejeitou envio: {errors}",
                        http_status=400,
                        service="salesforce",
                    )
                msg_id = (
                    (first.get("outputValues") or {}).get("messageId")
                    or resp.headers.get("Sforce-Limit-Info")
                    or f"SF-{uuid.uuid4().hex[:14]}"
                )
                return EmailSendResult(provider_message_id=str(msg_id), mode="live")

            if resp.status_code in SALESFORCE_RETRYABLE_STATUS_CODES and attempt < 3:
                time.sleep(WRITEBACK_BASE_BACKOFF_SECONDS * attempt)
                continue

            raise IntegrationError(
                f"Falha ao enviar e-mail via Salesforce API (HTTP {resp.status_code}).",
                http_status=resp.status_code,
                service="salesforce",
            )

        raise IntegrationError(
            f"Falha de rede no envio Salesforce após retentativas: {last_exc}",
            service="salesforce",
        )

    def health_check(self) -> tuple[str, str]:
        try:
            auth = self._token_provider.get_token()
            url = f"{auth.instance_url}/services/data/{self._settings.salesforce_api_version}/limits"
            with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                resp = client.get(url, headers={"Authorization": f"Bearer {auth.access_token}"})
            if resp.status_code == 200:
                return "OK", f"Salesforce API conectada ({auth.instance_url})"
            return "DEGRADED", f"Salesforce respondeu HTTP {resp.status_code}"
        except IntegrationError as exc:
            return "ERROR", str(exc)
