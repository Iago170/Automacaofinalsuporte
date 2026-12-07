"""Validação e sanitização rigorosa de e-mails contra Header Injection e XSS."""

from __future__ import annotations

import html
import re

from app.domain.exceptions import EmailValidationError

_EMAIL_REGEX = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")


def sanitize_and_validate_email(
    raw_email: str | None,
    *,
    allowlist: list[str] | None = None,
    blocklist: list[str] | None = None,
) -> str:
    """Valida sintaxe, bloqueia CR/LF (Header Injection) e aplica filtros de domínio."""
    if not raw_email:
        raise EmailValidationError("E-mail do destinatário ausente.")

    if "\r" in raw_email or "\n" in raw_email:
        raise EmailValidationError("Tentativa de Email Header Injection detectada (CR/LF).")

    email = raw_email.strip().lower()
    if len(email) > 254 or not _EMAIL_REGEX.match(email):
        raise EmailValidationError(f"Formato de e-mail inválido: '{raw_email}'.")

    domain = email.rsplit("@", 1)[1]
    normalized_blocklist = {d.strip().lower() for d in (blocklist or []) if d.strip()}
    if domain in normalized_blocklist:
        raise EmailValidationError(f"Domínio '{domain}' está bloqueado pela política de disparo.")

    normalized_allowlist = {d.strip().lower() for d in (allowlist or []) if d.strip()}
    if normalized_allowlist and domain not in normalized_allowlist:
        raise EmailValidationError(f"Domínio '{domain}' não pertence à allowlist configurada.")

    return email


def escape_html_value(value: str | None) -> str:
    """Escapa valores dinâmicos antes de interpolar no HTML do e-mail."""
    return html.escape(value or "", quote=True)
