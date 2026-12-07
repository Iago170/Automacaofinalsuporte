"""Serviço de gestão de usuários e perfis RBAC."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.exceptions import DomainError, NotFoundError
from app.domain.schemas import UserCreateOrUpdate, UserRoleUpdate
from app.repositories import audit_repository, user_repository
from app.repositories.orm_models import UserModel


def create_or_update_user_rbac(
    session: Session,
    *,
    payload: UserCreateOrUpdate,
    actor: UserModel,
    ip_address: str | None,
) -> UserModel:
    user = user_repository.create_or_update_user(
        session,
        email=payload.email,
        name=payload.name,
        role=payload.role,
        active=payload.active,
    )
    audit_repository.append_audit_log(
        session,
        event_type="USER_UPSERTED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="user",
        entity_id=str(user.id),
        payload={"email": user.email, "role": user.role, "active": user.active},
    )
    session.commit()
    session.refresh(user)
    return user


def update_user_role_or_status(
    session: Session,
    *,
    target_user_id: UUID,
    payload: UserRoleUpdate,
    actor: UserModel,
    ip_address: str | None,
) -> UserModel:
    user = user_repository.get_user_by_id(session, target_user_id)
    if user is None:
        raise NotFoundError("Usuário não encontrado.")
    if user.id == actor.id and payload.active is False:
        raise DomainError("Você não pode desativar o próprio usuário administrador.")

    previous = {"role": user.role, "active": user.active}
    if payload.role is not None:
        user.role = payload.role.value
    if payload.active is not None:
        user.active = payload.active

    audit_repository.append_audit_log(
        session,
        event_type="USER_UPDATED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="user",
        entity_id=str(user.id),
        payload={"previous": previous, "current": {"role": user.role, "active": user.active}},
    )
    session.commit()
    session.refresh(user)
    return user
