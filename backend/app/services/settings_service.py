"""Serviço de gestão de configurações e alternância segura TEST <-> PRODUCTION."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.domain.enums import EnvironmentMode, UserRole
from app.domain.exceptions import ConflictError, DomainError, ForbiddenError
from app.domain.schemas import EnvironmentSwitchRequest, SystemSettingsUpdate
from app.domain.spreadsheet_safety import starts_like_formula
from app.repositories import audit_repository, dispatch_repository, settings_repository
from app.repositories.orm_models import SystemSettingsModel, UserModel
from app.services.email_security import sanitize_and_validate_email
from app.services.email_template_security import (
    sanitize_body_template,
    validate_subject_template,
    validate_support_contact_info,
)

# Quem pode mudar o texto enviado aos clientes. A rota já exige estes perfis; a checagem
# se repete aqui (e num gatilho do banco) para que nenhum outro caminho do código escape.
EMAIL_TEMPLATE_EDITOR_ROLES = frozenset({UserRole.ADMIN.value, UserRole.COORDENADOR.value})


def _validate_target_status(raw_status: str) -> str:
    """O status é gravado na planilha compartilhada: não pode ser vazio nem parecer fórmula."""
    status = raw_status.strip()
    if not status:
        raise DomainError("Informe o status de finalização a gravar na planilha.")
    if starts_like_formula(status):
        raise DomainError("O status de finalização não pode começar com =, +, -, @ (seria fórmula no Excel).")
    return status


def update_settings(
    session: Session,
    *,
    payload: SystemSettingsUpdate,
    actor: UserModel,
    ip_address: str | None,
) -> SystemSettingsModel:
    row = settings_repository.get_or_create_settings(session)

    touches_email_template = any(
        value is not None
        for value in (
            payload.email_subject_template,
            payload.email_body_template,
            payload.support_contact_info,
        )
    )
    if touches_email_template and (not actor.active or actor.role not in EMAIL_TEMPLATE_EDITOR_ROLES):
        raise ForbiddenError("Somente ADMIN ou COORDENADOR pode alterar o e-mail ao cliente.")

    if payload.test_recipient_email is not None:
        row.test_recipient_email = sanitize_and_validate_email(payload.test_recipient_email)
    if payload.coordinator_email is not None:
        row.coordinator_email = sanitize_and_validate_email(payload.coordinator_email)
    if payload.coordinator_cc_emails is not None:
        row.coordinator_cc_emails = [
            sanitize_and_validate_email(addr) for addr in payload.coordinator_cc_emails if addr.strip()
        ]
    if payload.sync_cron_time is not None:
        row.sync_cron_time = payload.sync_cron_time
    if payload.daily_report_cron_time is not None:
        row.daily_report_cron_time = payload.daily_report_cron_time
    if payload.writeback_cron_time is not None:
        row.writeback_cron_time = payload.writeback_cron_time
    if payload.target_finalized_status is not None:
        row.target_finalized_status = _validate_target_status(payload.target_finalized_status)
    if payload.writeback_fill_handoff_date is not None:
        row.writeback_fill_handoff_date = payload.writeback_fill_handoff_date
    if payload.max_batch_size is not None:
        row.max_batch_size = payload.max_batch_size
    if payload.email_subject_template is not None:
        row.email_subject_template = validate_subject_template(payload.email_subject_template)
    if payload.email_body_template is not None:
        row.email_body_template = sanitize_body_template(payload.email_body_template)
    if payload.support_contact_info is not None:
        row.support_contact_info = validate_support_contact_info(payload.support_contact_info)
    if payload.email_domain_blocklist is not None:
        row.email_domain_blocklist = payload.email_domain_blocklist
    if payload.email_domain_allowlist is not None:
        row.email_domain_allowlist = payload.email_domain_allowlist

    row.version += 1
    row.updated_by_user_id = actor.id

    audit_repository.append_audit_log(
        session,
        event_type="SETTINGS_UPDATED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="system_settings",
        entity_id=str(row.version),
        payload=payload.model_dump(exclude_none=True),
    )
    session.commit()
    session.refresh(row)
    return row


def switch_environment_mode(
    session: Session,
    *,
    payload: EnvironmentSwitchRequest,
    actor: UserModel,
    ip_address: str | None,
) -> SystemSettingsModel:
    """Alterna entre HOMOLOGAÇÃO (TEST) e PRODUÇÃO exigindo frase explícita de confirmação."""
    expected_phrase = (
        "ATIVAR PRODUCAO" if payload.environment_mode == EnvironmentMode.PRODUCTION else "ATIVAR HOMOLOGACAO"
    )
    if payload.confirmation_phrase.strip().upper() != expected_phrase:
        raise DomainError(f"Frase de confirmação inválida. Digite exatamente: {expected_phrase}")
    if dispatch_repository.get_running_batch(session) is not None:
        raise ConflictError(
            "Há um lote de envio em andamento. Aguarde ele terminar para trocar entre Teste e Produção."
        )

    row = settings_repository.get_or_create_settings(session)
    previous = row.environment_mode
    row.environment_mode = payload.environment_mode.value
    row.version += 1
    row.updated_by_user_id = actor.id

    audit_repository.append_audit_log(
        session,
        event_type="ENVIRONMENT_MODE_SWITCHED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="system_settings",
        entity_id="environment_mode",
        payload={"from": previous, "to": row.environment_mode},
    )
    session.commit()
    session.refresh(row)
    return row
