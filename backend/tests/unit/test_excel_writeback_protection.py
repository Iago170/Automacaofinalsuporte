"""A gravação das 19h não pode sobrescrever linha movida para Hypercare/VIP depois do envio."""

from __future__ import annotations

from datetime import date
from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from app.domain.exceptions import DomainError
from app.integrations.excel_writeback import (
    WRITEBACK_PROTECTED_ROW,
    apply_writeback_to_workbook_bytes,
    apply_writebacks_to_workbook_bytes,
)
from app.integrations.protocols import WritebackEntry

SHEET = "Controle Implantação"
TARGET = "Implantação finalizada"


def _workbook(*rows: tuple[str, str, str, str]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    ws.append(["CNPJ", "Pedido", "Produto", "Status", "Data Tombamento"])
    for row in rows:
        ws.append([*row, None])
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _entry(cnpj: str, order: str) -> WritebackEntry:
    return WritebackEntry(
        cnpj_normalized=cnpj, order_number=order, product="CIOT", target_status=TARGET, handoff_date=date(2026, 12, 6)
    )


def _statuses(workbook_bytes: bytes) -> list[str]:
    ws = load_workbook(BytesIO(workbook_bytes))[SHEET]
    return [ws.cell(row=r, column=4).value for r in range(2, ws.max_row + 1)]


@pytest.mark.parametrize("protected", ["Em Hypercare", "Suporte Premium VIP", "  Em Hypercare  "])
def test_batch_keeps_protected_row_and_writes_the_others(protected: str) -> None:
    source = _workbook(
        ("11.111.111/0001-11", "P-1", "CIOT", "Pronto"),
        ("22.222.222/0001-22", "P-2", "CIOT", protected),
    )

    updated, per_entry = apply_writebacks_to_workbook_bytes(
        source,
        sheet_name=SHEET,
        entries=[_entry("11111111000111", "P-1"), _entry("22222222000122", "P-2")],
        fill_handoff_date=True,
    )

    assert per_entry == [1, WRITEBACK_PROTECTED_ROW]
    assert _statuses(updated) == [TARGET, protected]


def test_duplicate_key_with_one_protected_row_changes_nothing() -> None:
    source = _workbook(
        ("11.111.111/0001-11", "P-1", "CIOT", "Pronto"),
        ("11.111.111/0001-11", "P-1", "CIOT", "Em Hypercare"),
    )

    updated, per_entry = apply_writebacks_to_workbook_bytes(
        source, sheet_name=SHEET, entries=[_entry("11111111000111", "P-1")], fill_handoff_date=False
    )

    assert per_entry == [WRITEBACK_PROTECTED_ROW]
    assert _statuses(updated) == ["Pronto", "Em Hypercare"]


def test_single_retry_refuses_protected_row() -> None:
    source = _workbook(("11.111.111/0001-11", "P-1", "CIOT", "Suporte Premium VIP"))

    with pytest.raises(DomainError, match="Status protegido"):
        apply_writeback_to_workbook_bytes(
            source,
            sheet_name=SHEET,
            cnpj_normalized="11111111000111",
            order_number="P-1",
            product="CIOT",
            target_status=TARGET,
            fill_handoff_date=False,
            handoff_date=date(2026, 12, 6),
        )
