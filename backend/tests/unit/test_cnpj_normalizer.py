"""Testes unitários de normalização e formatação de CNPJ (13 -> 14 dígitos)."""

from app.parsers.cnpj import format_cnpj, normalize_cnpj


def test_normalize_cnpj_pads_13_digits_and_strips_nbsp() -> None:
    assert normalize_cnpj("2.606.844/0001-06\xa0") == "02606844000106"
    assert normalize_cnpj("2606844000106") == "02606844000106"
    assert normalize_cnpj(" 12.345.678/0001-90 ") == "12345678000190"


def test_normalize_cnpj_rejects_empty_or_invalid() -> None:
    assert normalize_cnpj(None) is None
    assert normalize_cnpj("   \xa0 ") is None
    assert normalize_cnpj("12345") is None


def test_format_cnpj() -> None:
    assert format_cnpj("02606844000106") == "02.606.844/0001-06"
