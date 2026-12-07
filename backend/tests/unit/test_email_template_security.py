"""Filtro do modelo de e-mail: HTML permitido, links seguros, variáveis e sintaxe de template."""

from __future__ import annotations

import pytest

from app.config.constants import (
    DEFAULT_EMAIL_BODY_TEMPLATE,
    DEFAULT_EMAIL_SUBJECT_TEMPLATE,
    DEFAULT_SUPPORT_CONTACT_INFO,
)
from app.domain.exceptions import EmailValidationError
from app.services.email_template_security import (
    EmailTemplateValidationError,
    sanitize_body_template,
    validate_subject_template,
    validate_support_contact_info,
)


def test_default_template_passes_unchanged() -> None:
    assert sanitize_body_template(DEFAULT_EMAIL_BODY_TEMPLATE) == DEFAULT_EMAIL_BODY_TEMPLATE.strip()
    assert validate_subject_template(DEFAULT_EMAIL_SUBJECT_TEMPLATE) == DEFAULT_EMAIL_SUBJECT_TEMPLATE
    assert validate_support_contact_info(DEFAULT_SUPPORT_CONTACT_INFO) == DEFAULT_SUPPORT_CONTACT_INFO


def test_rich_editor_output_is_accepted() -> None:
    body = (
        "<h2>Bem-vindo</h2><p><strong>Olá</strong>, <em>{{contato}}</em> <u>!</u> <s>x</s></p>"
        '<ol start="2"><li>Um</li></ol><ul><li>Dois</li></ul><blockquote>Nota</blockquote><hr>'
        '<p><a href="https://helpcenter.ndd.tech" target="_blank" rel="noopener noreferrer nofollow">Ajuda</a>'
        '<a href="{{suporte_portal}}">Portal</a><a href="mailto:{{suporte_email}}">E-mail</a>'
        '<a href="tel:+55 (49) 3251-8070">Telefone</a><br></p>'
    )

    assert sanitize_body_template(body) == body


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ("<script>alert(1)</script>", "<script>"),
        ("<SCRIPT SRC=//x.example/a.js></SCRIPT>", "<script>"),
        ("<img src=x onerror=alert(1)>", "<img>"),
        ("<svg onload=alert(1)>", "<svg>"),
        ("<iframe src=https://x.example></iframe>", "<iframe>"),
        ("<style>body{display:none}</style>", "<style>"),
        ("<form action=https://x.example><input name=senha></form>", "<form>"),
        ('<p onclick="roubar()">texto</p>', '"onclick"'),
        ('<p style="background:url(https://x.example)">texto</p>', '"style"'),
        ('<a href="javascript:alert(1)">x</a>', "links só podem"),
        ('<a href="jav&#x61;script:alert(1)">x</a>', "links só podem"),
        ('<a href="  JaVaScRiPt:alert(1)">x</a>', "links só podem"),
        ('<a href="data:text/html;base64,PHNjcmlwdD4=">x</a>', "links só podem"),
        ('<a href="vbscript:msgbox(1)">x</a>', "links só podem"),
        ('<a href="{{cliente}}">x</a>', "links só podem"),
        ('<a href="https://ok.example" target="_self">x</a>', "_blank"),
        ("<!--[if mso]><script>x</script><![endif]-->", "comentários"),
        ("<!DOCTYPE html><p>x</p>", "declarações"),
        ("<?php system('id'); ?>", "instruções"),
    ],
)
def test_dangerous_html_is_rejected(payload: str, expected: str) -> None:
    with pytest.raises(EmailTemplateValidationError, match="recusado") as exc_info:
        sanitize_body_template(payload)
    assert expected in str(exc_info.value)


@pytest.mark.parametrize(
    "payload",
    [
        "{{7*7}}",
        "{{ cliente }}",
        "{{config.__class__.__init__.__globals__}}",
        "{{''.__class__.__mro__[1].__subclasses__()}}",
        "{% import os %}{{ os.system('id') }}",
        "{# comentário #}",
        "${T(java.lang.Runtime).getRuntime().exec('id')}",
        "#{7*7}",
        "<%= `id` %>",
        "{{cliente}",
    ],
)
def test_template_engine_syntax_is_rejected(payload: str) -> None:
    with pytest.raises(EmailTemplateValidationError):
        sanitize_body_template(f"<p>{payload}</p>")
    with pytest.raises(EmailTemplateValidationError):
        validate_subject_template(f"Assunto {payload}")


def test_unknown_variable_is_named_in_the_error() -> None:
    with pytest.raises(EmailTemplateValidationError, match=r"\{\{senha_admin\}\}"):
        sanitize_body_template("<p>{{senha_admin}}</p>")


@pytest.mark.parametrize(
    "text",
    ["'; DROP TABLE users;--", "1' OR '1'='1", "Robert'); DELETE FROM system_settings;--"],
)
def test_sql_looking_text_is_kept_as_plain_text(text: str) -> None:
    # Não é bloqueado: as consultas são parametrizadas, então é só texto no e-mail.
    assert sanitize_body_template(f"<p>{text}</p>") == f"<p>{text}</p>"


def test_escaped_markup_stays_inert_text() -> None:
    assert sanitize_body_template("<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>") == (
        "<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>"
    )


@pytest.mark.parametrize("char", ["\x00", "\x1b", "\u202e", "\u200b"])
def test_invisible_control_characters_are_rejected(char: str) -> None:
    with pytest.raises(EmailTemplateValidationError, match="invisíveis"):
        sanitize_body_template(f"<p>Pague{char}aqui</p>")


@pytest.mark.parametrize(
    "subject",
    ["", "   ", "Assunto\r\nBcc: vitima@x.example", "x" * 251],
)
def test_invalid_subject_is_rejected(subject: str) -> None:
    with pytest.raises(EmailTemplateValidationError):
        validate_subject_template(subject)


def test_body_size_limit() -> None:
    with pytest.raises(EmailTemplateValidationError, match="máximo"):
        sanitize_body_template("<p>" + "a" * 50_001 + "</p>")


@pytest.mark.parametrize(
    "contact",
    [
        {"portal": "javascript:alert(1)"},
        {"central_ajuda": "https://ok.example\" onmouseover=\"x"},
        {"portal": "ftp://x.example"},
        {"telefone": "<b>123</b>"},
        {"telefone": "{{7*7}}"},
        {"email": "a@b.example\r\nBcc: x@y.example"},
        {"chave_nova": "valor"},
    ],
)
def test_invalid_support_contact_is_rejected(contact: dict[str, str]) -> None:
    with pytest.raises(EmailValidationError):
        validate_support_contact_info(contact)
