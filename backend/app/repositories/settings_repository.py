"""Repositório singleton versionado de configurações do sistema."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.config.constants import (
    AUDIT_EVENT_SETTINGS_DEFAULTS_UPGRADED,
    DEFAULT_EMAIL_BODY_TEMPLATE,
    DEFAULT_EMAIL_SUBJECT_TEMPLATE,
    DEFAULT_SUPPORT_CONTACT_INFO,
    LEGACY_EMAIL_BODY_TEMPLATE,
    LEGACY_EMAIL_SUBJECT_TEMPLATE,
    LEGACY_SUPPORT_CONTACT_INFO,
    STATUS_FINALIZADA,
)
from app.config.settings import get_settings
from app.repositories import audit_repository
from app.repositories.orm_models import SystemSettingsModel


def get_or_create_settings(session: Session) -> SystemSettingsModel:
    """Garante existência do registro singleton de configurações com defaults do ambiente."""
    record = session.get(SystemSettingsModel, 1)
    if record is not None:
        return record

    env = get_settings()
    record = SystemSettingsModel(
        id=1,
        version=1,
        environment_mode=env.default_environment_mode,
        test_recipient_email=env.default_test_recipient_email,
        coordinator_email=env.default_coordinator_email,
        coordinator_cc_emails=[],
        sync_cron_time=env.default_sync_cron_time,
        daily_report_cron_time=env.default_daily_report_cron_time,
        writeback_cron_time=env.default_writeback_cron_time,
        target_finalized_status=STATUS_FINALIZADA,
        writeback_fill_handoff_date=True,
        max_batch_size=env.max_batch_size,
        email_subject_template=DEFAULT_EMAIL_SUBJECT_TEMPLATE,
        email_body_template=DEFAULT_EMAIL_BODY_TEMPLATE,
        support_contact_info=dict(DEFAULT_SUPPORT_CONTACT_INFO),
        email_domain_blocklist=[],
        email_domain_allowlist=[],
        rule_engine_params={},
    )
    session.add(record)
    session.flush()
    return record


def upgrade_untouched_email_defaults(session: Session, record: SystemSettingsModel) -> list[str]:
    """Troca pelo padrão atual os campos de e-mail que ainda estão com o padrão antigo.

    Compara com o texto exato da versão anterior: se alguém editou o assunto, o corpo ou os
    canais do suporte, aquele campo não é tocado. Idempotente; roda na subida da API.
    """
    upgraded: list[str] = []
    if record.email_subject_template == LEGACY_EMAIL_SUBJECT_TEMPLATE:
        record.email_subject_template = DEFAULT_EMAIL_SUBJECT_TEMPLATE
        upgraded.append("email_subject_template")
    if record.email_body_template == LEGACY_EMAIL_BODY_TEMPLATE:
        record.email_body_template = DEFAULT_EMAIL_BODY_TEMPLATE
        upgraded.append("email_body_template")
    if dict(record.support_contact_info or {}) == LEGACY_SUPPORT_CONTACT_INFO:
        record.support_contact_info = dict(DEFAULT_SUPPORT_CONTACT_INFO)
        upgraded.append("support_contact_info")
    if not upgraded:
        return upgraded

    record.version += 1
    audit_repository.append_audit_log(
        session,
        event_type=AUDIT_EVENT_SETTINGS_DEFAULTS_UPGRADED,
        actor_name="Sistema",
        entity_type="system_settings",
        entity_id=str(record.version),
        payload={"fields": upgraded},
    )
    session.flush()
    return upgraded
