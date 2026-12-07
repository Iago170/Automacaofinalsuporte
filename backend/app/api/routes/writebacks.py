"""Rotas da fila de falhas parciais de write-back na planilha."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_integrations_dep, require_roles
from app.domain.enums import UserRole
from app.domain.schemas import WritebackFailureRead, WritebackRetryBatchRequest
from app.integrations.factory import IntegrationBundle
from app.repositories import writeback_repository
from app.repositories.database import get_db_session
from app.services import writeback_service

router = APIRouter(prefix="/api/writeback-failures", tags=["Falhas de Write-back"])


@router.get("", response_model=list[WritebackFailureRead])
def list_writeback_failures(
    status: str | None = Query(default=None),
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> list[WritebackFailureRead]:
    rows = writeback_repository.list_failures(db, status=status)
    return [WritebackFailureRead.model_validate(r) for r in rows]


@router.post("/{failure_id}/retry", response_model=WritebackFailureRead)
def retry_one_writeback(
    failure_id: UUID,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
) -> WritebackFailureRead:
    updated = writeback_service.retry_failure_by_id(
        db,
        failure_id=failure_id,
        spreadsheets=integrations.spreadsheets,
        actor=auth.user,
        ip_address=auth.ip_address,
    )
    return WritebackFailureRead.model_validate(updated)


@router.post("/retry-batch", response_model=list[WritebackFailureRead])
def retry_batch_writebacks(
    payload: WritebackRetryBatchRequest,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
) -> list[WritebackFailureRead]:
    updated = writeback_service.retry_failures_batch(
        db,
        failure_ids=payload.failure_ids,
        spreadsheets=integrations.spreadsheets,
        actor=auth.user,
        ip_address=auth.ip_address,
    )
    return [WritebackFailureRead.model_validate(r) for r in updated]
