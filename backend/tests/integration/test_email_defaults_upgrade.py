"""Troca do modelo de e-mail padrão antigo pelo novo sem sobrescrever o que alguém editou."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.constants import (
    AUDIT_EVENT_SETTINGS_DEFAULTS_UPGRADED,
    DEFAULT_EMAIL_BODY_TEMPLATE,
    DEFAULT_EMAIL_SUBJECT_TEMPLATE,
    DEFAULT_SUPPORT_CONTACT_INFO,
    LEGACY_EMAIL_BODY_TEMPLATE,
    LEGACY_EMAIL_SUBJECT_TEMPLATE,
    LEGACY_SUPPORT_CONTACT_INFO,
)
from app.repositories import settings_repository
from app.repositories.orm_models import AuditLogModel


def _legacy_row(db_session: Session):
    row = settings_repository.get_or_create_settings(db_session)
    row.email_subject_template = LEGACY_EMAIL_SUBJECT_TEMPLATE
    row.email_body_template = LEGACY_EMAIL_BODY_TEMPLATE
    row.support_contact_info = dict(LEGACY_SUPPORT_CONTACT_INFO)
    db_session.flush()
    return row


def test_untouched_legacy_defaults_are_replaced_and_audited(db_session: Session) -> None:
    row = _legacy_row(db_session)
    version_before = row.version

    upgraded = settings_repository.upgrade_untouched_email_defaults(db_session, row)

    assert upgraded == ["email_subject_template", "email_body_template", "support_contact_info"]
    assert row.email_subject_template == DEFAULT_EMAIL_SUBJECT_TEMPLATE
    assert row.email_body_template == DEFAULT_EMAIL_BODY_TEMPLATE
    assert row.support_contact_info == DEFAULT_SUPPORT_CONTACT_INFO
    assert row.version == version_before + 1
    events = db_session.scalars(
        select(AuditLogModel).where(AuditLogModel.event_type == AUDIT_EVENT_SETTINGS_DEFAULTS_UPGRADED)
    ).all()
    assert len(events) == 1


def test_edited_fields_are_kept(db_session: Session) -> None:
    row = _legacy_row(db_session)
    row.email_body_template = "<p>Texto personalizado pela coordenação</p>"
    row.support_contact_info = {**LEGACY_SUPPORT_CONTACT_INFO, "telefone": "(49) 1111-2222"}
    db_session.flush()

    upgraded = settings_repository.upgrade_untouched_email_defaults(db_session, row)

    assert upgraded == ["email_subject_template"]
    assert row.email_body_template == "<p>Texto personalizado pela coordenação</p>"
    assert row.support_contact_info["telefone"] == "(49) 1111-2222"


def test_second_run_does_nothing(db_session: Session) -> None:
    row = _legacy_row(db_session)
    settings_repository.upgrade_untouched_email_defaults(db_session, row)
    version_after_first = row.version

    assert settings_repository.upgrade_untouched_email_defaults(db_session, row) == []
    assert row.version == version_after_first
