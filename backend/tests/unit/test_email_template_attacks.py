"""Tentativas de invasão pela edição do e-mail de tombamento (filtro + montagem do e-mail).

Complementa test_email_template_security.py com truques de parser, injeção pelos dados do
cliente e tentativas de fazer o servidor avaliar código. Cada teste descreve o ataque.
"""

from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from app.services.email_renderer import render_client_handoff_email
from app.services.email_template_security import (
    EmailTemplateValidationError,
    sanitize_body_template,
    validate_subject_template,
)


def _item(**overrides: object) -> SimpleNamespace:
    base = {
        "client_name": "Cliente",
        "salesforce_contact_name": "Contato",
        "salesforce_contact_email": "contato@cliente.example",
        "cnpj_normalized": "11222333000181",
        "order_number": "PED-1",
        "product": "CIOT",
        "tms_name": None,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _settings_row(**overrides: object) -> SimpleNamespace:
    base = {
        "email_subject_template": "Finalização - {{cliente}}",
        "email_body_template": "<p>{{cliente}}</p>",
        "support_contact_info": {},
        "environment_mode": "PRODUCTION",
        "test_recipient_email": "teste@empresa.example",
        "email_domain_allowlist": [],
        "email_domain_blocklist": [],
    }
    base.update(overrides)
    return SimpleNamespace(**base)


# --- Truques de parser HTML -----------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        "<scr<script>ipt>alert(1)</script>",
        "<math><mtext><table><mglyph><style><img src=x onerror=alert(1)>",
        '<noscript><p title="</noscript><img src=x onerror=alert(1)>">',
        "<svg><animate onbegin=alert(1) attributeName=x></svg>",
        "<object data=javascript:alert(1)></object>",
        "<embed src=javascript:alert(1)>",
        "<base href=https://atacante.example/>",
        '<meta http-equiv="refresh" content="0;url=https://atacante.example">',
        "<link rel=stylesheet href=https://atacante.example/x.css>",
        "<template><script>alert(1)</script></template>",
        "<textarea><script>alert(1)</script></textarea>",
        "<p>a<b</p>",
        # Tag proibida sem atributo e sem fechamento: só a checagem da abertura a pega.
        "<p>Oi<img></p>",
        "<base>",
        "<meta>",
        "<iframe>",
    ],
)
def test_parser_confusion_payloads_are_rejected(payload: str) -> None:
    with pytest.raises(EmailTemplateValidationError):
        sanitize_body_template(payload)


@pytest.mark.parametrize(
    "payload",
    [
        '<a href="https://ok.example" href="javascript:alert(1)">x</a>',
        "<a href>x</a>",
        '<a href="//atacante.example">x</a>',
        '<a href="https://ok.example"\x0bonclick=x>x</a>',
        '<A HREF="JAVASCRIPT:alert(1)">x</A>',
        '<a href="java\nscript:alert(1)">x</a>',
        '<a href="&#106;avascript:alert(1)">x</a>',
        '<a href="tel:+55{{cliente}}">x</a>',
        '<P ONCLICK="roubar()">a</P>',
    ],
)
def test_link_and_attribute_bypasses_are_rejected(payload: str) -> None:
    with pytest.raises(EmailTemplateValidationError):
        sanitize_body_template(payload)


def test_unterminated_tag_is_rejected_instead_of_silently_dropping_text() -> None:
    with pytest.raises(EmailTemplateValidationError, match="incompleta"):
        sanitize_body_template('<p>Texto importante</p><a href="https://ok.example')


def test_entity_encoded_link_is_decoded_and_checked() -> None:
    assert sanitize_body_template('<a href="https:&#x2F;&#x2F;ok.example">x</a>') == (
        '<a href="https://ok.example">x</a>'
    )


# --- Fazer o servidor avaliar código --------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "{0.__class__.__mro__}",
        "{item.__init__.__globals__}",
        "%(cliente)s %s %r",
        "__import__('os').system('id')",
        "$(id) `id` ; rm -rf /",
    ],
)
def test_python_and_shell_syntax_is_never_evaluated(text: str) -> None:
    # Não é recusado (é texto comum), mas sai literal: o modelo nunca passa por format/eval/shell.
    row = _settings_row(email_body_template=f"<p>{text}</p>")

    rendered = render_client_handoff_email(_item(), row)

    assert rendered.html_body == f"<p>{text.replace('<', '&lt;')}</p>"


def test_template_stored_with_engine_syntax_is_refused_at_send_time() -> None:
    row = _settings_row(email_body_template="<p>{{ ''.__class__.__mro__[1].__subclasses__() }}</p>")

    with pytest.raises(EmailTemplateValidationError):
        render_client_handoff_email(_item(), row)


# --- Injeção pelos dados do cliente (planilha / Salesforce) ---------------------------------


def test_client_data_cannot_break_out_of_a_link_attribute() -> None:
    row = _settings_row(email_body_template='<a href="https://s.example/?c={{cliente}}">x</a>')
    item = _item(client_name='" onmouseover="alert(1)')

    rendered = render_client_handoff_email(item, row)

    assert 'href="https://s.example/?c=&quot; onmouseover=&quot;alert(1)"' in rendered.html_body


def test_client_data_cannot_inject_html() -> None:
    item = _item(client_name="<img src=x onerror=alert(1)><script>alert(1)</script>")

    rendered = render_client_handoff_email(item, _settings_row())

    assert "<img" not in rendered.html_body
    assert "<script" not in rendered.html_body
    assert "&lt;script&gt;" in rendered.html_body


def test_client_data_cannot_add_email_headers_through_the_subject() -> None:
    item = _item(client_name="ACME\r\nBcc: vitima@atacante.example")

    rendered = render_client_handoff_email(item, _settings_row())

    assert "\r" not in rendered.subject and "\n" not in rendered.subject
    assert rendered.subject == "Finalização - ACME  Bcc: vitima@atacante.example"


@pytest.mark.parametrize(
    "portal",
    [
        "javascript:alert(1)",
        'https://ok.example" onclick="alert(1)',
        "data:text/html;base64,PHNjcmlwdD4=",
        "//atacante.example",
    ],
)
def test_unsafe_support_link_saved_directly_in_database_never_reaches_the_client(portal: str) -> None:
    row = _settings_row(
        email_body_template='<a href="{{suporte_portal}}">Portal</a>',
        support_contact_info={"portal": portal},
    )

    rendered = render_client_handoff_email(_item(), row)

    assert rendered.html_body == '<a href="">Portal</a>'


def test_subject_tampered_in_database_is_refused_at_send_time() -> None:
    row = _settings_row(email_subject_template="Oi {{config}}")

    with pytest.raises(EmailTemplateValidationError):
        render_client_handoff_email(_item(), row)


# --- Negação de serviço ---------------------------------------------------------------------


def test_large_hostile_body_is_processed_quickly() -> None:
    # Perto do limite de 50 mil caracteres, com aninhamento e muitos atributos.
    hostile = ("<p><strong><em>" + "a" * 10 + "</em></strong></p>") * 1_100
    assert len(hostile) < 50_000

    started = time.perf_counter()
    sanitize_body_template(hostile)

    assert time.perf_counter() - started < 1.0


@pytest.mark.parametrize("payload", ["{{" * 20_000, "<" * 40_000, "<a " * 13_000])
def test_pathological_repetition_is_rejected_quickly(payload: str) -> None:
    started = time.perf_counter()
    with pytest.raises(EmailTemplateValidationError):
        sanitize_body_template(payload)

    assert time.perf_counter() - started < 1.0


def test_pathological_plain_text_is_accepted_quickly() -> None:
    started = time.perf_counter()

    assert sanitize_body_template("&" * 40_000) == "&amp;" * 40_000
    assert time.perf_counter() - started < 1.0


def test_subject_with_html_is_kept_as_plain_text() -> None:
    # O assunto nunca é HTML no e-mail; não há o que filtrar além de quebras e controles.
    assert validate_subject_template("<b>Oi</b> {{cliente}}") == "<b>Oi</b> {{cliente}}"
