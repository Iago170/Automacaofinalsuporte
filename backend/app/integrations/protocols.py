"""Interfaces (Protocols) desacopladas para provedores externos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.rules.contract import SalesforceContactEvidence


@dataclass(slots=True)
class EmailSendRequest:
    recipient_email: str
    subject: str
    html_body: str
    cnpj_normalized: str
    order_number: str
    product: str


@dataclass(slots=True)
class EmailSendResult:
    provider_message_id: str
    mode: str  # live | stub


@dataclass(slots=True)
class WritebackOutcome:
    updated_rows: int
    location_detail: str


@dataclass(slots=True, frozen=True)
class WritebackEntry:
    """Uma linha a gravar na planilha, localizada por (CNPJ + Pedido + Produto)."""

    cnpj_normalized: str
    order_number: str
    product: str
    target_status: str
    handoff_date: date


class SpreadsheetProvider(Protocol):
    """Provedor de leitura e write-back de planilhas (Graph SharePoint ou Local)."""

    def download_implantacao_bytes(self) -> bytes: ...

    def download_volumetria_bytes(self) -> bytes: ...

    def writeback_handoff_status(
        self,
        *,
        cnpj_normalized: str,
        order_number: str,
        product: str,
        target_status: str,
        fill_handoff_date: bool,
        handoff_date: date,
    ) -> WritebackOutcome: ...

    def writeback_handoff_statuses(
        self, entries: list[WritebackEntry], *, fill_handoff_date: bool
    ) -> list[int]:
        """Grava várias linhas baixando e subindo o arquivo UMA vez.

        Retorna as linhas atualizadas por entrada (0 = não encontrada), na mesma ordem.
        Lança exceção se o arquivo inteiro não puder ser lido ou salvo.
        """
        ...

    def health_check(self) -> tuple[str, str]: ...


class CrmContactProvider(Protocol):
    """Provedor de consulta cadastral e contato no Salesforce."""

    @property
    def mode_name(self) -> str: ...

    def fetch_contacts_by_cnpjs(self, cnpjs: list[str]) -> dict[str, SalesforceContactEvidence]: ...

    def health_check(self) -> tuple[str, str]: ...


class ClientEmailProvider(Protocol):
    """Provedor de disparo de e-mail ao cliente via Salesforce API."""

    @property
    def mode_name(self) -> str: ...

    def send_handoff_email(self, request: EmailSendRequest) -> EmailSendResult: ...


class DailyReportMailProvider(Protocol):
    """Provedor de envio do Relatório Diário e alertas internos via Microsoft Graph Mail."""

    def send_html_mail(
        self,
        *,
        to_email: str,
        cc_emails: list[str],
        subject: str,
        html_body: str,
    ) -> str: ...

    def health_check(self) -> tuple[str, str]: ...
