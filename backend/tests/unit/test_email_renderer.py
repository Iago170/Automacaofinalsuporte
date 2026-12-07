"""Modelo de e-mail ao cliente: saudação pela hora, variáveis do suporte e escape de valores."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from app.config.constants import (
    DEFAULT_EMAIL_BODY_TEMPLATE,
    DEFAULT_EMAIL_SUBJECT_TEMPLATE,
    DEFAULT_SUPPORT_CONTACT_INFO,
)
from app.services.email_renderer import greeting_for, render_client_handoff_email

SP = ZoneInfo("America/Sao_Paulo")


def _item(**overrides: object) -> SimpleNamespace:
    base = {
        "client_name": "Transportadora Exemplo Ltda",
        "salesforce_contact_name": "Maria Teste",
        "salesforce_contact_email": "maria@cliente-exemplo.com.br",
        "cnpj_normalized": "11222333000181",
        "order_number": "PED-001",
        "product": "nddCargo",
        "tms_name": "TMS Exemplo",
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _settings_row(**overrides: object) -> SimpleNamespace:
    base = {
        "email_subject_template": DEFAULT_EMAIL_SUBJECT_TEMPLATE,
        "email_body_template": DEFAULT_EMAIL_BODY_TEMPLATE,
        "support_contact_info": dict(DEFAULT_SUPPORT_CONTACT_INFO),
        "environment_mode": "PRODUCTION",
        "test_recipient_email": "homologacao@empresa-exemplo.com.br",
        "email_domain_allowlist": [],
        "email_domain_blocklist": [],
    }
    base.update(overrides)
    return SimpleNamespace(**base)


@pytest.mark.parametrize(
    ("hour", "expected"),
    [(4, "Boa noite"), (5, "Bom dia"), (11, "Bom dia"), (12, "Boa tarde"), (17, "Boa tarde"), (18, "Boa noite")],
)
def test_greeting_follows_local_hour(hour: int, expected: str) -> None:
    assert greeting_for(datetime(2026, 12, 4, hour, 30, tzinfo=SP)) == expected


def test_default_template_renders_subject_greeting_and_support_links() -> None:
    rendered = render_client_handoff_email(
        _item(), _settings_row(), now=datetime(2026, 12, 4, 9, 0, tzinfo=SP)  # type: ignore[arg-type]
    )

    assert rendered.subject == "Finalização Implantação - Transportadora Exemplo Ltda"
    assert rendered.html_body.startswith("<p>Bom dia,</p>")
    assert '<a href="https://suportelog.ellevo.com/attendant/home">Suporte Log - NDD</a>' in rendered.html_body
    assert '<a href="https://helpcenter.ndd.tech">https://helpcenter.ndd.tech</a>' in rendered.html_body
    assert "+55 (49) 3251-8070 (opção 2)" in rendered.html_body
    assert 'href="mailto:suportelog@ndd.tech"' in rendered.html_body
    assert "{{" not in rendered.subject + rendered.html_body


def test_test_mode_keeps_prefix_on_new_subject() -> None:
    rendered = render_client_handoff_email(
        _item(), _settings_row(environment_mode="TEST"), now=datetime(2026, 12, 4, 15, 0, tzinfo=SP)  # type: ignore[arg-type]
    )

    assert rendered.subject == "[TESTE] Finalização Implantação - Transportadora Exemplo Ltda"
    assert rendered.effective_recipient == "homologacao@empresa-exemplo.com.br"
    assert "<p>Boa tarde,</p>" in rendered.html_body


def test_client_name_is_escaped_in_body() -> None:
    row = _settings_row(email_body_template="<p>{{cliente}}</p>")
    rendered = render_client_handoff_email(
        _item(client_name='<img src=x onerror="alert(1)">'), row, now=datetime(2026, 12, 4, 9, 0, tzinfo=SP)  # type: ignore[arg-type]
    )

    assert "<img" not in rendered.html_body
    assert "&lt;img" in rendered.html_body
