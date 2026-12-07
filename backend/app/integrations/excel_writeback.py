"""Helper compartilhado de write-back seguro por chave composta (CNPJ + Pedido + Produto)."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Any

from openpyxl import load_workbook

from app.config.constants import (
    COL_CNPJ_ALIASES,
    COL_DATA_TOMBAMENTO_ALIASES,
    COL_PEDIDO_ALIASES,
    COL_PRODUTO_ALIASES,
    COL_STATUS_ALIASES,
    IMPLANTACAO_HEADER_ROW_NUMBER,
    STATUS_PROTECTED_EXACT,
)
from app.domain.exceptions import DomainError
from app.integrations.protocols import WritebackEntry
from app.parsers.cnpj import normalize_cnpj

# Retorno de _apply_entry_to_sheet quando a linha está em Hypercare/VIP na planilha.
# A gravação acontece horas depois do envio: se alguém moveu o cliente para um status
# protegido nesse intervalo, a rotina não pode sobrescrever.
WRITEBACK_PROTECTED_ROW = -1

PROTECTED_ROW_MESSAGE = (
    "Status protegido na planilha (Em Hypercare / Suporte Premium VIP): "
    "a linha mudou depois do envio e não foi sobrescrita."
)


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("\xa0", " ").strip()


def _find_col(headers: list[str], aliases: tuple[str, ...]) -> int | None:
    lower_aliases = {a.lower() for a in aliases}
    for idx, header in enumerate(headers, start=1):
        if header in aliases or header.lower() in lower_aliases:
            return idx
    return None


def _detect_writeback_columns(sheet: Any) -> tuple[int, dict[str, int]]:
    """Detecta a linha de cabeçalho (priorizando linha 7) e índices 1-based das colunas."""
    candidate_rows = [IMPLANTACAO_HEADER_ROW_NUMBER] + [r for r in range(1, 16) if r != IMPLANTACAO_HEADER_ROW_NUMBER]
    for row_idx in candidate_rows:
        if row_idx > sheet.max_row:
            continue
        headers = [_clean_text(sheet.cell(row=row_idx, column=c).value) for c in range(1, sheet.max_column + 1)]
        cnpj_col = _find_col(headers, COL_CNPJ_ALIASES)
        pedido_col = _find_col(headers, COL_PEDIDO_ALIASES)
        prod_col = _find_col(headers, COL_PRODUTO_ALIASES)
        status_col = _find_col(headers, COL_STATUS_ALIASES)
        if cnpj_col and pedido_col and prod_col and status_col:
            return row_idx, {
                "cnpj": cnpj_col,
                "pedido": pedido_col,
                "produto": prod_col,
                "status": status_col,
                "data_tombamento": _find_col(headers, COL_DATA_TOMBAMENTO_ALIASES) or 0,
            }
    raise DomainError("Cabeçalho para write-back não localizado na aba de implantação.")


# CNPJ é None em linha sem CNPJ: a linha fica no índice, mas nunca casa com um envio.
RowKey = tuple[str | None, str, str]


def _index_rows_by_key(sheet: Any, header_row: int, cols: dict[str, int]) -> dict[RowKey, list[int]]:
    """Lê a planilha uma vez: (CNPJ + Pedido + Produto) -> linhas.

    Sem o índice, cada gravação percorria a planilha inteira: O(envios × linhas).
    """
    index: dict[RowKey, list[int]] = {}
    for row_idx in range(header_row + 1, sheet.max_row + 1):
        key = (
            normalize_cnpj(sheet.cell(row=row_idx, column=cols["cnpj"]).value),
            _clean_text(sheet.cell(row=row_idx, column=cols["pedido"]).value),
            _clean_text(sheet.cell(row=row_idx, column=cols["produto"]).value),
        )
        index.setdefault(key, []).append(row_idx)
    return index


def _apply_entry_to_sheet(
    sheet: Any,
    rows_by_key: dict[RowKey, list[int]],
    cols: dict[str, int],
    entry: WritebackEntry,
    *,
    fill_handoff_date: bool,
) -> int:
    """Atualiza todas as linhas que correspondem exatamente a (CNPJ + Pedido + Produto).

    Retorna WRITEBACK_PROTECTED_ROW, sem alterar nada, se alguma dessas linhas estiver
    hoje em status protegido (Hypercare/VIP).
    """
    matching_rows = rows_by_key.get((entry.cnpj_normalized, entry.order_number, entry.product), [])

    if any(
        _clean_text(sheet.cell(row=row_idx, column=cols["status"]).value) in STATUS_PROTECTED_EXACT
        for row_idx in matching_rows
    ):
        return WRITEBACK_PROTECTED_ROW

    updated_rows = 0
    for row_idx in matching_rows:
        status_cell = sheet.cell(row=row_idx, column=cols["status"])
        status_cell.value = entry.target_status
        # Força texto: o openpyxl grava como fórmula qualquer string iniciada por "=".
        status_cell.data_type = "s"
        if fill_handoff_date and cols["data_tombamento"] > 0:
            sheet.cell(row=row_idx, column=cols["data_tombamento"]).value = entry.handoff_date
        updated_rows += 1
    return updated_rows


def apply_writebacks_to_workbook_bytes(
    workbook_bytes: bytes,
    *,
    sheet_name: str,
    entries: list[WritebackEntry],
    fill_handoff_date: bool,
) -> tuple[bytes, list[int]]:
    """Aplica várias gravações num único carregamento do arquivo.

    Retorna o arquivo atualizado e as linhas alteradas por entrada (0 = não encontrada,
    WRITEBACK_PROTECTED_ROW = linha em status protegido, mantida como está).
    """
    workbook = load_workbook(BytesIO(workbook_bytes))
    try:
        if sheet_name not in workbook.sheetnames:
            raise DomainError(f"Aba '{sheet_name}' não encontrada para write-back.")
        sheet = workbook[sheet_name]
        header_row, cols = _detect_writeback_columns(sheet)
        rows_by_key = _index_rows_by_key(sheet, header_row, cols)
        updated_per_entry = [
            _apply_entry_to_sheet(sheet, rows_by_key, cols, entry, fill_handoff_date=fill_handoff_date)
            for entry in entries
        ]
        out = BytesIO()
        workbook.save(out)
        return out.getvalue(), updated_per_entry
    finally:
        workbook.close()


def apply_writeback_to_workbook_bytes(
    workbook_bytes: bytes,
    *,
    sheet_name: str,
    cnpj_normalized: str,
    order_number: str,
    product: str,
    target_status: str,
    fill_handoff_date: bool,
    handoff_date: date,
) -> tuple[bytes, int]:
    """Versão de um item (retentativa manual/automática de falhas)."""
    entry = WritebackEntry(
        cnpj_normalized=cnpj_normalized,
        order_number=order_number,
        product=product,
        target_status=target_status,
        handoff_date=handoff_date,
    )
    updated_bytes, (updated_rows,) = apply_writebacks_to_workbook_bytes(
        workbook_bytes, sheet_name=sheet_name, entries=[entry], fill_handoff_date=fill_handoff_date
    )
    if updated_rows == WRITEBACK_PROTECTED_ROW:
        raise DomainError(PROTECTED_ROW_MESSAGE)
    if updated_rows == 0:
        raise DomainError(
            f"Registro não encontrado na planilha para write-back: "
            f"CNPJ={cnpj_normalized}, Pedido={order_number}, Produto={product}."
        )
    return updated_bytes, updated_rows
