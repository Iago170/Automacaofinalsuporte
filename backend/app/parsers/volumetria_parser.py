"""Parser do relatório de volumetria (Relatório Volumetria Clientes.csv)."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from io import StringIO

from app.config.constants import (
    VOLUMETRIA_ENCODINGS,
    VOLUMETRIA_REQUIRED_COLUMNS,
    VOLUMETRIA_SEPARATORS,
)
from app.domain.exceptions import DomainError
from app.parsers.cnpj import normalize_cnpj
from app.rules.contract import VolumetriaEvidence, VolumetriaTipoResumo


@dataclass(slots=True)
class VolumetriaParseResult:
    by_cnpj: dict[str, VolumetriaEvidence]
    valid_rows: int
    skipped_rows: int
    encoding_detected: str
    separator_detected: str


def _decode_csv_bytes(content: bytes) -> tuple[str, str]:
    """Detecta encoding automaticamente (priorizando UTF-16 com BOM do SQL export)."""
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16"), "utf-16"
    if content.startswith(b"\xef\xbb\xbf"):
        return content.decode("utf-8-sig"), "utf-8-sig"

    for enc in VOLUMETRIA_ENCODINGS:
        try:
            text = content.decode(enc)
            if "CNPJ" in text[:400]:
                return text, enc
        except UnicodeDecodeError:
            continue
    raise DomainError("Não foi possível decodificar o CSV de volumetria (UTF-16 / UTF-8).")


def _detect_separator(first_line: str) -> str:
    for sep in VOLUMETRIA_SEPARATORS:
        cols = {c.strip() for c in first_line.split(sep)}
        if VOLUMETRIA_REQUIRED_COLUMNS.issubset(cols):
            return sep
    raise DomainError("Cabeçalho obrigatório (CNPJ, TipoOperacao, Qtd) não encontrado na volumetria.")


def _parse_brl_decimal(raw_value: str | None) -> Decimal:
    """Converte string monetária 'R$ 1.234,56' para Decimal('1234.56')."""
    if not raw_value:
        return Decimal("0")
    cleaned = raw_value.replace("R$", "").replace("\xa0", "").strip()
    if not cleaned:
        return Decimal("0")
    normalized = cleaned.replace(".", "").replace(",", ".")
    try:
        return Decimal(normalized)
    except InvalidOperation:
        return Decimal("0")


def _parse_qtd(raw_value: str | None) -> int:
    if not raw_value:
        return 0
    cleaned = raw_value.strip()
    if not cleaned:
        return 0
    try:
        return int(float(cleaned.replace(",", ".")))
    except ValueError:
        return 0


@dataclass(slots=True)
class _TipoAccumulator:
    total_qtd: int = 0
    total_valor: Decimal = Decimal("0")
    meses: set[str] = field(default_factory=set)


def parse_volumetria_csv(content: bytes) -> VolumetriaParseResult:
    """Lê o CSV de volumetria removendo separadores ---- e rodapé SQL."""
    text, encoding = _decode_csv_bytes(content)
    lines = text.splitlines()
    if not lines:
        raise DomainError("Arquivo de volumetria está vazio.")

    separator = _detect_separator(lines[0])
    reader = csv.DictReader(StringIO(text), delimiter=separator)

    grouped: dict[str, dict[str, _TipoAccumulator]] = {}
    valid_rows = 0
    skipped_rows = 0

    for row in reader:
        raw_cnpj = (row.get("CNPJ") or "").strip()
        # Regra: filtrar mantendo apenas linhas onde CNPJ contém exclusivamente dígitos (13-14)
        if not raw_cnpj or not raw_cnpj.isdigit():
            skipped_rows += 1
            continue

        cnpj_norm = normalize_cnpj(raw_cnpj)
        if not cnpj_norm:
            skipped_rows += 1
            continue

        valid_rows += 1
        qtd = _parse_qtd(row.get("Qtd"))
        if qtd <= 0:
            continue

        tipo = (row.get("TipoOperacao") or "").strip()
        if not tipo:
            continue

        valor = _parse_brl_decimal(row.get("Valor"))
        mes = (row.get("MesReferencia") or "").strip()

        cnpj_bucket = grouped.setdefault(cnpj_norm, {})
        acc = cnpj_bucket.setdefault(tipo, _TipoAccumulator())
        acc.total_qtd += qtd
        acc.total_valor += valor
        if mes:
            acc.meses.add(mes)

    by_cnpj: dict[str, VolumetriaEvidence] = {}
    for cnpj_norm, tipos_map in grouped.items():
        resumos = [
            VolumetriaTipoResumo(
                tipo_operacao=tipo,
                total_qtd=acc.total_qtd,
                total_valor=acc.total_valor,
                meses_referencia=sorted(acc.meses),
            )
            for tipo, acc in sorted(tipos_map.items())
        ]
        by_cnpj[cnpj_norm] = VolumetriaEvidence(
            cnpj_normalized=cnpj_norm,
            encontrado_na_volumetria=True,
            operacoes_com_emissao=resumos,
            tipos_emitidos=set(tipos_map.keys()),
        )

    return VolumetriaParseResult(
        by_cnpj=by_cnpj,
        valid_rows=valid_rows,
        skipped_rows=skipped_rows,
        encoding_detected=encoding,
        separator_detected=separator,
    )
