"""Adaptador Salesforce Stub (SALESFORCE_MODE=stub) enquanto credenciais reais não são inseridas."""

from __future__ import annotations

import uuid

from app.config.logging import get_logger
from app.config.settings import Settings
from app.integrations.protocols import EmailSendRequest, EmailSendResult
from app.parsers.cnpj import normalize_cnpj
from app.rules.contract import SalesforceContactEvidence

_logger = get_logger(__name__)


class SalesforceStubClient:
    """Fornece contatos sintéticos e IDs rastreáveis até que SALESFORCE_MODE=live seja ativado."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def mode_name(self) -> str:
        return "stub"

    def fetch_contacts_by_cnpjs(self, cnpjs: list[str]) -> dict[str, SalesforceContactEvidence]:
        results: dict[str, SalesforceContactEvidence] = {}
        for raw in cnpjs:
            cnpj_norm = normalize_cnpj(raw)
            if not cnpj_norm:
                continue
            results[cnpj_norm] = SalesforceContactEvidence(
                encontrado_no_salesforce=True,
                account_id=f"001STUB{cnpj_norm[-8:]}",
                contact_name="Contato Implantação (Stub Salesforce)",
                contact_email=f"contato.{cnpj_norm}@cliente-homolog.example.com",
                extra_fields={"stub": True},
            )
        return results

    def send_handoff_email(self, request: EmailSendRequest) -> EmailSendResult:
        msg_id = f"SF-STUB-{uuid.uuid4().hex[:12].upper()}"
        _logger.info(
            "salesforce_stub_email_sent",
            recipient=request.recipient_email,
            cnpj=request.cnpj_normalized,
            order=request.order_number,
            product=request.product,
            message_id=msg_id,
        )
        return EmailSendResult(provider_message_id=msg_id, mode="stub")

    def health_check(self) -> tuple[str, str]:
        return (
            "STUB",
            "API Salesforce pré-pronta em modo STUB (defina SALESFORCE_MODE=live e credenciais no .env).",
        )
