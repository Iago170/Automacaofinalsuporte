"""Testes unitários do parser de Implantações.xlsx (skiprows=6, strip, duplicados, list_oculto)."""

from app.parsers.implantacao_parser import parse_implantacao_excel
from tests.conftest import build_synthetic_implantacao_xlsx


def test_implantacao_parser_reads_row7_strips_product_and_tracks_edge_cases() -> None:
    xlsx = build_synthetic_implantacao_xlsx(
        [
            {
                "Pedido": "PED-100",
                "Cliente": "Transportadora Alfa",
                "CNPJ": "1234567800019",  # 13 dígitos -> 01234567800019
                "Status": "Pendente tombar para suporte",
                "Produto": "CIOT ",  # espaço à direita
                "TMS": "NDD",
            },
            {
                "Pedido": "PED-100",
                "Cliente": "Transportadora Alfa",
                "CNPJ": "01.234.567/8000-19\xa0",
                "Status": "Pendente tombar para suporte",
                "Produto": "CIOT",
                "TMS": "NDD",
            },
            {
                "Pedido": "PED-200",
                "Cliente": "Transportadora Sem CNPJ",
                "CNPJ": None,
                "Status": "Implantação finalizada",
                "Produto": "VPO",
            },
        ],
        list_oculto_tms=["NDD", "SSW", "Soften (N_Int)"],
    )

    parsed = parse_implantacao_excel(xlsx)
    assert parsed.header_row_detected == 7
    assert parsed.total_raw_rows == 3
    assert parsed.rows_without_cnpj == 1
    assert parsed.duplicate_key_count == 1
    assert len(parsed.items) == 1
    assert parsed.items[0].cnpj_normalized == "01234567800019"
    assert parsed.items[0].product == "CIOT"
    assert parsed.items[0].row_numbers == [8, 9]
    assert "Soften (N_Int)" in parsed.catalog_tms_names
