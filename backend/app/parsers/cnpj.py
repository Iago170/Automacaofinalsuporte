"""Normalização e formatação de CNPJ (13 -> 14 dígitos)."""

from __future__ import annotations

import re

_NON_DIGIT_RE = re.compile(r"\D+")


def normalize_cnpj(raw_value: str | int | float | None) -> str | None:
    """Normaliza CNPJ removendo máscara/espaços/\xa0 e completando 13 dígitos com zero à esquerda."""
    if raw_value is None:
        return None
    cleaned = str(raw_value).replace("\xa0", "").strip()
    if not cleaned:
        return None
    digits = _NON_DIGIT_RE.sub("", cleaned)
    if not digits:
        return None
    if len(digits) == 13:
        return digits.zfill(14)
    if len(digits) == 14:
        return digits
    return None


def format_cnpj(cnpj_normalized: str) -> str:
    """Formata CNPJ de 14 dígitos para XX.XXX.XXX/XXXX-XX."""
    digits = _NON_DIGIT_RE.sub("", cnpj_normalized or "")
    if len(digits) != 14:
        return cnpj_normalized
    return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"
