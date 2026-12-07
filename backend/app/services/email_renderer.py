"""Renderização segura de e-mail ao cliente com suporte a Modo Homologação (TEST)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config.settings import get_settings
from app.domain.enums import EnvironmentMode
from app.parsers.cnpj import format_cnpj
from app.repositories.orm_models import OnboardingItemModel, SystemSettingsModel
from app.services.email_security import escape_html_value, sanitize_and_validate_email
from app.services.email_template_security import (
    URL_VARIABLES,
    is_safe_href,
    sanitize_body_template,
    validate_subject_template,
)


@dataclass(slots=True)
class RenderedClientEmail:
    effective_recipient: str
    original_client_email: str | None
    subject: str
    html_body: str


_PLACEHOLDER_RE = re.compile(r"\{\{([a-z_]+)\}\}")


def _apply_placeholders(template: str, variables: dict[str, str], *, escape_values: bool) -> str:
    """Troca cada {{variavel}} numa única passada.

    Uma passada só: um valor vindo do Salesforce/planilha que contenha "{{suporte_email}}"
    entra como texto e não é expandido de novo.
    """

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in variables:
            return match.group(0)
        raw_val = variables[key]
        return escape_html_value(raw_val) if escape_values else raw_val

    return _PLACEHOLDER_RE.sub(_replace, template)


def greeting_for(moment: datetime) -> str:
    """Saudação pela hora local de quem recebe: o modelo não pode fixar "Boa tarde"."""
    if 5 <= moment.hour < 12:
        return "Bom dia"
    if 12 <= moment.hour < 18:
        return "Boa tarde"
    return "Boa noite"


def render_client_handoff_email(
    item: OnboardingItemModel,
    settings_row: SystemSettingsModel,
    *,
    now: datetime | None = None,
) -> RenderedClientEmail:
    """Renderiza assunto/corpo escapados e redireciona para e-mail de teste em modo TEST.

    `now` existe para testes; no uso normal é a hora atual no fuso da aplicação.
    """
    local_now = now or datetime.now(ZoneInfo(get_settings().app_timezone))
    support_info = settings_row.support_contact_info or {}
    variables = {
        "saudacao": greeting_for(local_now),
        "cliente": item.client_name,
        "contato": item.salesforce_contact_name or item.client_name,
        "cnpj": format_cnpj(item.cnpj_normalized),
        "pedido": item.order_number,
        "produto": item.product,
        "tms": item.tms_name or "Não informado",
        "suporte_email": str(support_info.get("email") or ""),
        "suporte_telefone": str(support_info.get("telefone") or ""),
        "suporte_portal": str(support_info.get("portal") or ""),
        "suporte_central_ajuda": str(support_info.get("central_ajuda") or ""),
        # Mantida para modelos antigos que ainda usem {{suporte_horario}}.
        "suporte_horario": str(support_info.get("horario") or ""),
    }

    # Um link de suporte inválido (gravado antes desta validação ou direto no banco) vira
    # vazio em vez de sair como href "javascript:" para o cliente.
    for key in URL_VARIABLES:
        if variables[key] and not is_safe_href(variables[key]):
            variables[key] = ""

    # Revalida o modelo a cada envio: se o banco tiver sido alterado por fora da tela, o
    # envio falha com motivo claro em vez de mandar HTML não filtrado aos clientes.
    subject_template = validate_subject_template(settings_row.email_subject_template)
    body_template = sanitize_body_template(settings_row.email_body_template)

    subject = _apply_placeholders(subject_template, variables, escape_values=False)
    subject = subject.replace("\r", " ").replace("\n", " ").strip()
    html_body = _apply_placeholders(body_template, variables, escape_values=True)

    env_mode = EnvironmentMode(settings_row.environment_mode)
    original_email = item.salesforce_contact_email

    if env_mode == EnvironmentMode.TEST:
        test_email = sanitize_and_validate_email(settings_row.test_recipient_email)
        prefixed_subject = f"[TESTE] {subject}" if not subject.startswith("[TESTE]") else subject
        banner = (
            "<div style='padding:8px 12px;margin-bottom:12px;border:1px solid #b45309;background:#fffbeb;'>"
            f"<strong>MODO HOMOLOGAÇÃO (TESTE)</strong> — Destinatário real no Salesforce: "
            f"{escape_html_value(original_email or 'Não encontrado')}</div>"
        )
        return RenderedClientEmail(
            effective_recipient=test_email,
            original_client_email=original_email,
            subject=prefixed_subject,
            html_body=banner + html_body,
        )

    validated_client_email = sanitize_and_validate_email(
        original_email,
        allowlist=settings_row.email_domain_allowlist,
        blocklist=settings_row.email_domain_blocklist,
    )
    return RenderedClientEmail(
        effective_recipient=validated_client_email,
        original_client_email=validated_client_email,
        subject=subject,
        html_body=html_body,
    )
