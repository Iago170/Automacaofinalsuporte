"""Provedor local de planilhas para desenvolvimento (nunca altera arquivos originais)."""

from __future__ import annotations

import shutil
import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import TypeVar

from app.config.settings import Settings
from app.domain.exceptions import DomainError
from app.integrations.excel_writeback import (
    apply_writeback_to_workbook_bytes,
    apply_writebacks_to_workbook_bytes,
)
from app.integrations.protocols import WritebackEntry, WritebackOutcome

T = TypeVar("T")


class LocalSpreadsheetClient:
    """Lê arquivos locais e grava write-back em cópia de trabalho isolada."""

    _write_lock = threading.Lock()

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _implantacao_source_path(self) -> Path:
        return self._settings.resolve_local_path(self._settings.local_implantacao_path)

    def _volumetria_source_path(self) -> Path:
        return self._settings.resolve_local_path(self._settings.local_volumetria_path)

    def _writeback_target_path(self) -> Path:
        target = self._settings.resolve_local_path(self._settings.local_writeback_output_path)
        if not target.is_absolute():
            project_root = Path(__file__).resolve().parents[3]
            target = project_root / target
        return target

    def download_implantacao_bytes(self) -> bytes:
        working = self._writeback_target_path()
        if working.exists():
            return working.read_bytes()
        source = self._implantacao_source_path()
        if not source.exists():
            raise DomainError(f"Planilha local de implantação não encontrada: {source}")
        return source.read_bytes()

    def download_volumetria_bytes(self) -> bytes:
        source = self._volumetria_source_path()
        if not source.exists():
            raise DomainError(f"Arquivo local de volumetria não encontrado: {source}")
        return source.read_bytes()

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
        """Atualiza cópia de trabalho local preservando intactos os arquivos em planilhas/."""
        updated_rows = self._apply_to_working_copy(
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
        return WritebackOutcome(updated_rows=updated_rows, location_detail=str(self._writeback_target_path()))

    def writeback_handoff_statuses(
        self, entries: list[WritebackEntry], *, fill_handoff_date: bool
    ) -> list[int]:
        return self._apply_to_working_copy(
            lambda current: apply_writebacks_to_workbook_bytes(
                current,
                sheet_name=self._settings.graph_implantacao_sheet_name,
                entries=entries,
                fill_handoff_date=fill_handoff_date,
            )
        )

    def _apply_to_working_copy(self, apply: Callable[[bytes], tuple[bytes, T]]) -> T:
        with self._write_lock:
            working = self._writeback_target_path()
            working.parent.mkdir(parents=True, exist_ok=True)
            if not working.exists():
                source = self._implantacao_source_path()
                if not source.exists():
                    raise DomainError(f"Planilha local de implantação não encontrada: {source}")
                shutil.copy2(source, working)

            updated_bytes, result = apply(working.read_bytes())
            working.write_bytes(updated_bytes)
            return result

    def health_check(self) -> tuple[str, str]:
        imp_ok = self._implantacao_source_path().exists()
        vol_ok = self._volumetria_source_path().exists()
        if imp_ok and vol_ok:
            return "STUB", f"Modo local ativo ({self._implantacao_source_path().name})"
        return "ERROR", "Arquivos locais de implantação ou volumetria ausentes."
