"""Leitura e write-back resiliente de planilhas no SharePoint / OneDrive via Microsoft Graph."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date
from typing import TypeVar
from urllib.parse import quote

import httpx

from app.config.constants import (
    GRAPH_RETRYABLE_STATUS_CODES,
    WRITEBACK_BASE_BACKOFF_SECONDS,
    WRITEBACK_MAX_ATTEMPTS_PER_CALL,
)
from app.config.settings import Settings
from app.domain.exceptions import DomainError, IntegrationError
from app.integrations.excel_writeback import (
    apply_writeback_to_workbook_bytes,
    apply_writebacks_to_workbook_bytes,
)
from app.integrations.graph_auth import GraphTokenProvider
from app.integrations.protocols import WritebackEntry, WritebackOutcome

T = TypeVar("T")


class GraphSharePointClient:
    """Conector SharePoint/OneDrive via Microsoft Graph (Sites.Selected)."""

    def __init__(self, settings: Settings, token_provider: GraphTokenProvider) -> None:
        self._settings = settings
        self._token_provider = token_provider

    def _build_item_content_url(self, file_path: str) -> str:
        clean_path = "/" + file_path.lstrip("/")
        encoded_path = quote(clean_path, safe="/")
        if self._settings.graph_sharepoint_drive_id:
            return (
                f"https://graph.microsoft.com/v1.0/drives/"
                f"{self._settings.graph_sharepoint_drive_id}/root:{encoded_path}:/content"
            )
        if self._settings.graph_sharepoint_site_id:
            return (
                f"https://graph.microsoft.com/v1.0/sites/"
                f"{self._settings.graph_sharepoint_site_id}/drive/root:{encoded_path}:/content"
            )
        raise IntegrationError(
            "GRAPH_SHAREPOINT_DRIVE_ID ou GRAPH_SHAREPOINT_SITE_ID não configurado.",
            service="microsoft_graph_sharepoint",
        )

    def _download_bytes(self, file_path: str) -> bytes:
        url = self._build_item_content_url(file_path)
        token = self._token_provider.get_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        try:
            with httpx.Client(timeout=self._settings.http_timeout_seconds, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise IntegrationError(
                f"Erro de rede ao baixar '{file_path}' do SharePoint: {exc}",
                service="microsoft_graph_sharepoint",
            ) from exc

        if resp.status_code >= 400:
            raise IntegrationError(
                f"Falha ao baixar '{file_path}' do SharePoint (HTTP {resp.status_code}).",
                http_status=resp.status_code,
                service="microsoft_graph_sharepoint",
            )
        return resp.content

    def download_implantacao_bytes(self) -> bytes:
        return self._download_bytes(self._settings.graph_implantacao_file_path)

    def download_volumetria_bytes(self) -> bytes:
        return self._download_bytes(self._settings.graph_volumetria_file_path)

    def writeback_handoff_status(
        self,
        *,
        cnpj_normalized: str,
        order_number: str,
        product: str,
        target_status: str,
        fill_handoff_date: bool,
        handoff_date: date,
    ) -> WritebackOutcome:
        """Grava um item (retentativas de falha) com retry 423/429."""
        updated_rows = self._download_apply_upload(
            lambda current: apply_writeback_to_workbook_bytes(
                current,
                sheet_name=self._settings.graph_implantacao_sheet_name,
                cnpj_normalized=cnpj_normalized,
                order_number=order_number,
                product=product,
                target_status=target_status,
                fill_handoff_date=fill_handoff_date,
                handoff_date=handoff_date,
            )
        )
        return WritebackOutcome(
            updated_rows=updated_rows,
            location_detail=f"SharePoint ({self._settings.graph_implantacao_file_path})",
        )

    def writeback_handoff_statuses(
        self, entries: list[WritebackEntry], *, fill_handoff_date: bool
    ) -> list[int]:
        """Gravação diária em lote: um download e um upload para todos os itens."""
        return self._download_apply_upload(
            lambda current: apply_writebacks_to_workbook_bytes(
                current,
                sheet_name=self._settings.graph_implantacao_sheet_name,
                entries=entries,
                fill_handoff_date=fill_handoff_date,
            )
        )

    def _download_apply_upload(self, apply: Callable[[bytes], tuple[bytes, T]]) -> T:
        """Baixa a versão atual, aplica a alteração e sobe; em 423/429 repete do download.

        Repetir a partir do download (e não só o upload) evita sobrescrever o que alguém
        salvou na planilha entre uma tentativa e outra.
        """
        url = self._build_item_content_url(self._settings.graph_implantacao_file_path)
        last_status: int | None = None
        last_error: str = "Falha desconhecida no write-back SharePoint."

        for attempt in range(1, WRITEBACK_MAX_ATTEMPTS_PER_CALL + 1):
            updated_bytes, result = apply(self.download_implantacao_bytes())
            token = self._token_provider.get_access_token()
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            }
            try:
                with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                    resp = client.put(url, content=updated_bytes, headers=headers)
            except httpx.HTTPError as exc:
                last_error = f"Erro de rede no upload do write-back: {exc}"
                time.sleep(WRITEBACK_BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)))
                continue

            if resp.status_code in (200, 201):
                return result

            last_status = resp.status_code
            last_error = f"SharePoint retornou HTTP {resp.status_code} ao gravar write-back."
            if resp.status_code in GRAPH_RETRYABLE_STATUS_CODES and attempt < WRITEBACK_MAX_ATTEMPTS_PER_CALL:
                time.sleep(WRITEBACK_BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)))
                continue
            break

        raise IntegrationError(
            last_error, http_status=last_status, service="microsoft_graph_sharepoint"
        )

    def health_check(self) -> tuple[str, str]:
        try:
            self._token_provider.get_access_token()
            self._build_item_content_url(self._settings.graph_implantacao_file_path)
            return "OK", f"SharePoint Graph configurado ({self._settings.graph_implantacao_file_path})"
        except (IntegrationError, DomainError) as exc:
            return "ERROR", str(exc)
