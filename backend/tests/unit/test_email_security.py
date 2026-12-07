"""Testes unitários de segurança de e-mail (Header Injection, domínios e HTML escape)."""

import pytest

from app.domain.exceptions import EmailValidationError
from app.services.email_security import escape_html_value, sanitize_and_validate_email


def test_blocks_crlf_header_injection() -> None:
    with pytest.raises(EmailValidationError):
        sanitize_and_validate_email("cliente@empresa.com.br\r\nBcc: atacante@evil.com")


def test_enforces_allowlist_and_blocklist() -> None:
    with pytest.raises(EmailValidationError):
        sanitize_and_validate_email("teste@mailinator.com", blocklist=["mailinator.com"])

    with pytest.raises(EmailValidationError):
        sanitize_and_validate_email("user@externo.com", allowlist=["empresa.com.br"])

    assert sanitize_and_validate_email("User@Empresa.COM.BR", allowlist=["empresa.com.br"]) == "user@empresa.com.br"


def test_html_escape_prevents_xss_in_email_body() -> None:
    assert escape_html_value("<script>alert(1)</script>") == "&lt;script&gt;alert(1)&lt;/script&gt;"
