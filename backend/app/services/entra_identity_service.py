"""Vinculação segura entre a conta Microsoft Entra ID e o usuário local (papel RBAC).

Regra central: a identidade de uma pessoa é o `oid`, que é imutável e nunca é
reaproveitado pelo Entra. O e-mail (`preferred_username`) é só um rótulo: pode ser
renomeado ou reatribuído a outra pessoa (ex.: UPN de ex-funcionário reaproveitado).
Por isso o e-mail serve apenas para reivindicar, uma única vez, um pré-cadastro que
ainda não tem dono, e nunca para transferir um usuário de uma conta Microsoft para outra.
"""

from __future__ import annotations

from typing import NoReturn

from sqlalchemy.orm import Session

from app.config.constants import (
    AUDIT_EVENT_LOGIN_BLOCKED_IDENTITY_CONFLICT,
    AUDIT_EVENT_PREPROVISIONED_USER_CLAIMED,
    PREPROVISIONED_OID_PREFIX,
)
from app.domain.enums import UserRole
from app.domain.exceptions import ForbiddenError
from app.integrations.entra_oidc_client import EntraUserClaims
from app.repositories import audit_repository, user_repository
from app.repositories.orm_models import UserModel

IDENTITY_CONFLICT_MESSAGE = (
    "Este e-mail já está vinculado a outra conta Microsoft no sistema. "
    "Procure um administrador para revisar o cadastro."
)


def resolve_entra_user(
    session: Session,
    *,
    claims: EntraUserClaims,
    initial_admin_email: str,
    ip_address: str | None,
) -> UserModel:
    """Retorna o usuário local da conta Microsoft autenticada, criando-o se necessário."""
    known_user = user_repository.get_user_by_oid(session, claims.oid)
    if known_user is not None:
        _ensure_email_not_owned_by_another_user(session, claims, known_user, ip_address)
        return _apply_profile(session, known_user, claims)

    same_email_user = user_repository.get_user_by_email(session, claims.email)
    if same_email_user is None:
        return user_repository.create_entra_user(
            session,
            microsoft_oid=claims.oid,
            email=claims.email,
            name=claims.name,
            role=_role_for_new_user(claims.email, initial_admin_email),
        )

    if not _is_unclaimed_preprovisioned(same_email_user):
        _block_identity_conflict(session, claims, same_email_user, ip_address)
    return _claim_preprovisioned_user(session, same_email_user, claims, ip_address)


def _role_for_new_user(email: str, initial_admin_email: str) -> UserRole:
    # Sem a antiga regra "primeiro usuário vira ADMIN": com banco vazio, qualquer pessoa
    # do tenant que logasse primeiro ganharia acesso total.
    if email.strip().lower() == initial_admin_email.strip().lower():
        return UserRole.ADMIN
    return UserRole.VISUALIZADOR


def _is_unclaimed_preprovisioned(user: UserModel) -> bool:
    return user.microsoft_oid.startswith(PREPROVISIONED_OID_PREFIX)


def _apply_profile(session: Session, user: UserModel, claims: EntraUserClaims) -> UserModel:
    return user_repository.apply_entra_profile(
        session, user, microsoft_oid=claims.oid, email=claims.email, name=claims.name
    )


def _ensure_email_not_owned_by_another_user(
    session: Session, claims: EntraUserClaims, user: UserModel, ip_address: str | None
) -> None:
    """Bloqueia renomeação de UPN para um e-mail que já pertence a outro usuário local."""
    email_owner = user_repository.get_user_by_email(session, claims.email)
    if email_owner is not None and email_owner.id != user.id:
        _block_identity_conflict(session, claims, email_owner, ip_address)


def _claim_preprovisioned_user(
    session: Session, user: UserModel, claims: EntraUserClaims, ip_address: str | None
) -> UserModel:
    claimed = _apply_profile(session, user, claims)
    audit_repository.append_audit_log(
        session,
        event_type=AUDIT_EVENT_PREPROVISIONED_USER_CLAIMED,
        actor_user_id=claimed.id,
        actor_oid=claims.oid,
        actor_name=claims.name,
        actor_email=claims.email,
        ip_address=ip_address,
        entity_type="user",
        entity_id=str(claimed.id),
        payload={"role": claimed.role},
    )
    return claimed


def _block_identity_conflict(
    session: Session, claims: EntraUserClaims, existing_user: UserModel, ip_address: str | None
) -> NoReturn:
    """Registra a tentativa e recusa o login sem tocar no usuário existente."""
    audit_repository.append_audit_log(
        session,
        event_type=AUDIT_EVENT_LOGIN_BLOCKED_IDENTITY_CONFLICT,
        actor_oid=claims.oid,
        actor_name=claims.name,
        actor_email=claims.email,
        ip_address=ip_address,
        entity_type="user",
        entity_id=str(existing_user.id),
        payload={"reason": "email_bound_to_other_microsoft_account"},
    )
    # Commit antes do raise: a auditoria precisa persistir mesmo com o login recusado.
    session.commit()
    raise ForbiddenError(IDENTITY_CONFLICT_MESSAGE)
