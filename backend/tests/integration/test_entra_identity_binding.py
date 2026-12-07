"""Vinculação de identidade Entra: o oid identifica a pessoa; o e-mail nunca transfere contas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.constants import (
    AUDIT_EVENT_LOGIN_BLOCKED_IDENTITY_CONFLICT,
    AUDIT_EVENT_PREPROVISIONED_USER_CLAIMED,
    PLACEHOLDER_INITIAL_ADMIN_EMAIL,
)
from app.config.settings import Settings
from app.domain.enums import UserRole
from app.domain.exceptions import ForbiddenError
from app.integrations.entra_oidc_client import EntraUserClaims
from app.repositories import user_repository
from app.repositories.orm_models import AuditLogModel
from app.services.entra_identity_service import resolve_entra_user

INITIAL_ADMIN = "chefe@empresa.com.br"
TENANT = "11111111-1111-1111-1111-111111111111"


def _claims(oid: str, email: str, name: str = "Pessoa Teste") -> EntraUserClaims:
    return EntraUserClaims(oid=oid, email=email, name=name, tid=TENANT)


def _login(session: Session, oid: str, email: str):
    return resolve_entra_user(
        session, claims=_claims(oid, email), initial_admin_email=INITIAL_ADMIN, ip_address="10.0.0.5"
    )


def _audit_events(session: Session) -> list[str]:
    return list(session.scalars(select(AuditLogModel.event_type)).all())


def test_first_user_in_empty_database_is_not_promoted_to_admin(db_session: Session) -> None:
    user = _login(db_session, "oid-a", "qualquer@empresa.com.br")

    assert user.role == UserRole.VISUALIZADOR.value


def test_configured_initial_admin_email_becomes_admin(db_session: Session) -> None:
    user = _login(db_session, "oid-chefe", INITIAL_ADMIN)

    assert user.role == UserRole.ADMIN.value


def test_known_oid_keeps_role_when_upn_is_renamed(db_session: Session) -> None:
    original = _login(db_session, "oid-a", "antigo@empresa.com.br")
    original.role = UserRole.COORDENADOR.value

    renamed = _login(db_session, "oid-a", "novo@empresa.com.br")

    assert renamed.id == original.id
    assert renamed.email == "novo@empresa.com.br"
    assert renamed.role == UserRole.COORDENADOR.value


def test_reused_email_does_not_inherit_existing_admin(db_session: Session) -> None:
    admin = _login(db_session, "oid-ex-funcionario", INITIAL_ADMIN)

    with pytest.raises(ForbiddenError):
        _login(db_session, "oid-novo-funcionario", INITIAL_ADMIN)

    db_session.refresh(admin)
    assert admin.microsoft_oid == "oid-ex-funcionario"
    assert AUDIT_EVENT_LOGIN_BLOCKED_IDENTITY_CONFLICT in _audit_events(db_session)


def test_preprovisioned_user_is_claimed_once_by_oid(db_session: Session) -> None:
    pre = user_repository.create_or_update_user(
        db_session, email="maria@empresa.com.br", name="Maria", role=UserRole.COORDENADOR, active=True
    )

    claimed = _login(db_session, "oid-maria", "maria@empresa.com.br")

    assert claimed.id == pre.id
    assert claimed.microsoft_oid == "oid-maria"
    assert claimed.role == UserRole.COORDENADOR.value
    assert AUDIT_EVENT_PREPROVISIONED_USER_CLAIMED in _audit_events(db_session)

    with pytest.raises(ForbiddenError):
        _login(db_session, "oid-outra-conta", "maria@empresa.com.br")


def test_renaming_upn_onto_email_of_another_user_is_blocked(db_session: Session) -> None:
    _login(db_session, "oid-a", "a@empresa.com.br")
    other = _login(db_session, "oid-b", "b@empresa.com.br")

    with pytest.raises(ForbiddenError):
        _login(db_session, "oid-a", "b@empresa.com.br")

    db_session.refresh(other)
    assert other.microsoft_oid == "oid-b"


def test_production_rejects_placeholder_initial_admin_email() -> None:
    with pytest.raises(ValidationError, match="INITIAL_ADMIN_EMAIL"):
        Settings(
            app_env="production",
            dev_local_auth_enabled=False,
            cookie_secure=True,
            spreadsheet_source="graph",
            session_secret_key="super-secret-prod-key-with-more-than-32-chars",
            entra_tenant_id=TENANT,
            entra_client_id="22222222-2222-2222-2222-222222222222",
            entra_client_secret="secret-entra",
            database_url="postgresql+psycopg://u:p@host:5432/db?sslmode=require",
            initial_admin_email=PLACEHOLDER_INITIAL_ADMIN_EMAIL,
        )
