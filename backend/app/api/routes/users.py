"""Rotas de gestão de usuários e papéis RBAC."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, require_roles
from app.domain.enums import UserRole
from app.domain.schemas import UserCreateOrUpdate, UserRead, UserRoleUpdate
from app.repositories import user_repository
from app.repositories.database import get_db_session
from app.services import user_service

router = APIRouter(prefix="/api/users", tags=["Usuários e RBAC"])


@router.get("", response_model=list[UserRead])
def list_all_users(
    _auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR)),
    db: Session = Depends(get_db_session),
) -> list[UserRead]:
    return [UserRead.model_validate(u) for u in user_repository.list_users(db)]


@router.post("", response_model=UserRead)
def create_or_update_user(
    payload: UserCreateOrUpdate,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db_session),
) -> UserRead:
    user = user_service.create_or_update_user_rbac(
        db, payload=payload, actor=auth.user, ip_address=auth.ip_address
    )
    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead)
def update_user_role(
    user_id: UUID,
    payload: UserRoleUpdate,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db_session),
) -> UserRead:
    user = user_service.update_user_role_or_status(
        db, target_user_id=user_id, payload=payload, actor=auth.user, ip_address=auth.ip_address
    )
    return UserRead.model_validate(user)
