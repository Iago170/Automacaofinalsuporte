"""Parser da planilha Implantações.xlsx (aba Controle Implantação e list_oculto)."""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
from typing import Any

from openpyxl import load_workbook

from app.config.constants import (
    COL_CLIENTE_ALIASES,
    COL_CNPJ_ALIASES,
    COL_PARCEIRO_ALIASES,
    COL_PEDIDO_ALIASES,
    COL_PRODUTO_ALIASES,
    COL_RESPONSAVEL_ALIASES,
    COL_STATUS_ALIASES,
    COL_TMS_ALIASES,
    IMPLANTACAO_DEFAULT_SHEET_NAME,
    IMPLANTACAO_HEADER_ROW_NUMBER,
    IMPLANTACAO_LIST_HEADER_ROW_NUMBER,
    IMPLANTACAO_LIST_SHEET_NAME,
)
from app.domain.exceptions import DomainError
from app.parsers.cnpj import normalize_cnpj


@dataclass(slots=True)
class ImplantacaoRow:
    cnpj_normalized: str
    order_number: str
    product: str
    client_name: str
    spreadsheet_status: str
    partner_name: str | None = None
    tms_name: str | None = None
    responsible_name: str | None = None
    row_numbers: list[int] = field(default_factory=list)


@dataclass(slots=True)
class ImplantacaoParseResult:
    items: list[ImplantacaoRow]
    total_raw_rows: int
    rows_without_cnpj: int
    rows_without_order: int
    duplicate_key_count: int
    catalog_tms_names: list[str]
    header_row_detected: int
    sheet_name: str


def _clean_cell_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("\xa0", " ").strip()


def _resolve_column_indices(header_cells: list[Any]) -> dict[str, int]:
    """Mapeia cabeçalhos conhecidos para índices 0-based."""
    normalized_headers = [_clean_cell_text(c) for c in header_cells]
    alias_groups: dict[str, tuple[str, ...]] = {
        "pedido": COL_PEDIDO_ALIASES,
        "cliente": COL_CLIENTE_ALIASES,
        "cnpj": COL_CNPJ_ALIASES,
        "parceiro": COL_PARCEIRO_ALIASES,
        "status": COL_STATUS_ALIASES,
        "produto": COL_PRODUTO_ALIASES,
        "tms": COL_TMS_ALIASES,
        "responsavel": COL_RESPONSAVEL_ALIASES,
    }
    col_map: dict[str, int] = {}
    for field_name, aliases in alias_groups.items():
        for idx, header in enumerate(normalized_headers):
            if header in aliases or header.lower() in {a.lower() for a in aliases}:
                col_map[field_name] = idx
                break
    return col_map


def _detect_header_row(rows_iter: list[tuple[Any, ...]]) -> tuple[int, dict[str, int]]:
    """Tenta linha 7 (skiprows=6) e faz fallback automático nas linhas 1..15."""
    preferred_idx = IMPLANTACAO_HEADER_ROW_NUMBER - 1
    if preferred_idx < len(rows_iter):
        col_map = _resolve_column_indices(list(rows_iter[preferred_idx]))
        if {"cnpj", "status", "produto"}.issubset(col_map):
            return IMPLANTACAO_HEADER_ROW_NUMBER, col_map

    for idx, row_values in enumerate(rows_iter[:15], start=1):
        col_map = _resolve_column_indices(list(row_values))
        if {"cnpj", "status", "produto"}.issubset(col_map):
            return idx, col_map

    raise DomainError(
        "Cabeçalho obrigatório (CNPJ, Status, Produto) não localizado na aba Controle Implantação."
    )


def _extract_list_oculto_tms(workbook: Any) -> list[str]:
    """Lê nomes de TMS da aba list_oculto (skiprows=1) quando disponível."""
    if IMPLANTACAO_LIST_SHEET_NAME not in workbook.sheetnames:
        return []
    sheet = workbook[IMPLANTACAO_LIST_SHEET_NAME]
    rows = list(sheet.iter_rows(min_row=IMPLANTACAO_LIST_HEADER_ROW_NUMBER, max_row=200, values_only=True))
    if not rows:
        return []

    header = [_clean_cell_text(c) for c in rows[0]]
    tms_col = next((i for i, h in enumerate(header) if h.upper() == "TMS"), None)
    if tms_col is None:
        return []

    names: list[str] = []
    seen_upper: set[str] = set()
    for row in rows[1:]:
        if tms_col >= len(row):
            continue
        val = _clean_cell_text(row[tms_col])
        if val and val.upper() not in seen_upper:
            seen_upper.add(val.upper())
            names.append(val)
    return names


def _build_row_model(
    row_values: tuple[Any, ...], col_map: dict[str, int], row_num: int, cnpj: str
) -> ImplantacaoRow:
    def get_col(key: str) -> str:
        idx = col_map.get(key)
        if idx is None or idx >= len(row_values):
            return ""
        return _clean_cell_text(row_values[idx])

    order = get_col("pedido") or f"SEM-PEDIDO-L{row_num}"
    product = get_col("produto")
    client = get_col("cliente") or "Cliente não informado"
    status = get_col("status")
    return ImplantacaoRow(
        cnpj_normalized=cnpj,
        order_number=order,
        product=product,
        client_name=client,
        spreadsheet_status=status,
        partner_name=get_col("parceiro") or None,
        tms_name=get_col("tms") or None,
        responsible_name=get_col("responsavel") or None,
        row_numbers=[row_num],
    )


def parse_implantacao_excel(
    content: bytes, sheet_name: str = IMPLANTACAO_DEFAULT_SHEET_NAME
) -> ImplantacaoParseResult:
    """Lê Implantações.xlsx aplicando skiprows=6, normalização de CNPJ e consolidação por chave."""
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise DomainError(f"Falha ao abrir planilha Implantações.xlsx: {exc}") from exc

    try:
        if sheet_name not in workbook.sheetnames:
            raise DomainError(f"Aba '{sheet_name}' não encontrada na planilha de implantação.")

        sheet = workbook[sheet_name]
        preview_rows = list(sheet.iter_rows(min_row=1, max_row=15, values_only=True))
        header_row_num, col_map = _detect_header_row(preview_rows)

        deduped: dict[tuple[str, str, str], ImplantacaoRow] = {}
        total_raw_rows = 0
        rows_without_cnpj = 0
        rows_without_order = 0
        duplicate_key_count = 0

        for row_num, row_values in enumerate(
            sheet.iter_rows(min_row=header_row_num + 1, values_only=True),
            start=header_row_num + 1,
        ):
            if not any(v is not None and _clean_cell_text(v) != "" for v in row_values):
                continue
            total_raw_rows += 1

            cnpj_idx = col_map["cnpj"]
            raw_cnpj = row_values[cnpj_idx] if cnpj_idx < len(row_values) else None
            cnpj_norm = normalize_cnpj(raw_cnpj)
            if not cnpj_norm:
                rows_without_cnpj += 1
                continue

            pedido_idx = col_map.get("pedido")
            raw_order = (
                _clean_cell_text(row_values[pedido_idx])
                if pedido_idx is not None and pedido_idx < len(row_values)
                else ""
            )
            if not raw_order:
                rows_without_order += 1

            item = _build_row_model(row_values, col_map, row_num, cnpj_norm)
            key = (item.cnpj_normalized, item.order_number, item.product)
            if key in deduped:
                duplicate_key_count += 1
                deduped[key].row_numbers.append(row_num)
                # Mantém os dados mais recentes da planilha para a mesma chave composta
                deduped[key].spreadsheet_status = item.spreadsheet_status or deduped[key].spreadsheet_status
                deduped[key].tms_name = item.tms_name or deduped[key].tms_name
                deduped[key].partner_name = item.partner_name or deduped[key].partner_name
                deduped[key].responsible_name = item.responsible_name or deduped[key].responsible_name
            else:
                deduped[key] = item

        catalog_tms = _extract_list_oculto_tms(workbook)
        return ImplantacaoParseResult(
            items=list(deduped.values()),
            total_raw_rows=total_raw_rows,
            rows_without_cnpj=rows_without_cnpj,
            rows_without_order=rows_without_order,
            duplicate_key_count=duplicate_key_count,
            catalog_tms_names=catalog_tms,
            header_row_detected=header_row_num,
            sheet_name=sheet_name,
        )
    finally:
        workbook.close()
