"""Testes unitários do parser de volumetria UTF-16 TAB com filtro de lixo SQL."""

from decimal import Decimal

from app.parsers.volumetria_parser import parse_volumetria_csv
from tests.conftest import build_synthetic_volumetria_csv


def test_volumetria_parser_utf16_filters_separators_footer_and_zero_qtd() -> None:
    csv_bytes = build_synthetic_volumetria_csv([
        ("1234567800019", "Cliente Alfa", "CIOT COM MF", "2026-10", "R$ 1.234,56", 12, "NDDCARGO"),
        ("01234567800019", "Cliente Alfa", "Pedágio", "2026-11", "R$ 500,00", 5, "NDDCARGO"),
        ("99999999000199", "Cliente Zero", "CIOT SEM MF", "2026-11", "R$ 0,00", 0, "NDDCARGO"),
    ])

    parsed = parse_volumetria_csv(csv_bytes)
    assert parsed.encoding_detected == "utf-16"
    assert parsed.separator_detected == "\t"
    assert parsed.valid_rows == 3
    assert parsed.skipped_rows == 2  # linha ---- e rodapé (3 rows affected)

    alfa = parsed.by_cnpj["01234567800019"]
    assert alfa.tipos_emitidos == {"CIOT COM MF", "Pedágio"}
    assert alfa.operacoes_com_emissao[0].total_valor == Decimal("1234.56")
    assert "99999999000199" not in parsed.by_cnpj
