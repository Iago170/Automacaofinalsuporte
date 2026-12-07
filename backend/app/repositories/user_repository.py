"""Repositório de usuários e RBAC."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config.constants import PREPROVISIONED_OID_PREFIX
from app.domain.enums import UserRole
from app.repositories.orm_models import UserModel


def get_user_by_id(session: Session, user_id: UUID) -> UserModel | None:
    return session.get(UserModel, user_id)


def get_user_by_oid(session: Session, microsoft_oid: str) -> UserModel | None:
    return session.scalar(select(UserModel).where(UserModel.microsoft_oid == microsoft_oid))


def get_user_by_email(session: Session, email: str) -> UserModel | None:
    return session.scalar(select(UserModel).where(func.lower(UserModel.email) == email.strip().lower()))


def list_users(session: Session) -> list[UserModel]:
    return list(session.scalars(select(UserModel).order_by(UserModel.name.asc())).all())


def create_entra_user(
    session: Session, *, microsoft_oid: str, email: str, name: str, role: UserRole
) -> UserModel:
    """Cria usuário no 1º login Microsoft. O papel é decidido pelo serviço de identidade."""
    user = UserModel(
        microsoft_oid=microsoft_oid,
        email=email.strip().lower(),
        name=name.strip() or email,
        role=role.value,
        active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    session.add(user)
    session.flush()
    return user


def apply_entra_profile(
    session: Session, user: UserModel, *, microsoft_oid: str, email: str, name: str
) -> UserModel:
    """Grava oid/e-mail/nome vindos do Entra sem alterar papel nem status do usuário."""
    user.microsoft_oid = microsoft_oid
    user.email = email.strip().lower()
    user.name = name.strip() or email
    user.last_login_at = datetime.now(timezone.utc)
    session.flush()
    return user


def create_or_update_user(
    session: Session, *, email: str, name: str, role: UserRole, active: bool
) -> UserModel:
    """Pré-cadastra ou atualiza usuário pelo e-mail corporativo."""
    existing = get_user_by_email(session, email)
    if existing is not None:
        existing.name = name.strip()
        existing.role = role.value
        existing.active = active
        session.flush()
        return existing

    user = UserModel(
        microsoft_oid=f"{PREPROVISIONED_OID_PREFIX}{email.strip().lower()}",
        email=email.strip().lower(),
        name=name.strip(),
        role=role.value,
        active=active,
    )
    session.add(user)
    session.flush()
    return user
