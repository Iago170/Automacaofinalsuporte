"""Rotas de consulta à trilha imutável de auditoria."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, require_roles
from app.domain.enums import UserRole
from app.domain.schemas import AuditLogRead
from app.repositories import audit_repository
from app.repositories.database import get_db_session

router = APIRouter(prefix="/api/audit-logs", tags=["Auditoria"])


@router.get("", response_model=list[AuditLogRead])
def list_audit_logs(
    event_type: str | None = Query(default=None),
    actor_email: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> list[AuditLogRead]:
    rows = audit_repository.list_audit_logs(
        db, event_type=event_type, actor_email=actor_email, limit=limit
    )
    return [AuditLogRead.model_validate(r) for r in rows]
