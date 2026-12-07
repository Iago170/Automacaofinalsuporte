"""Rotas de prévia e execução assistida de lotes de tombamento."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import (
    AuthContext,
    get_batch_runner,
    get_integrations_dep,
    rate_limit_dispatch,
    require_roles,
)
from app.domain.enums import AuthorizationType, UserRole
from app.domain.exceptions import ForbiddenError
from app.domain.schemas import (
    BatchExecuteRequest,
    BatchPreviewRequest,
    BatchPreviewResponse,
    BatchProgressRead,
    DispatchHistoryRead,
)
from app.integrations.factory import IntegrationBundle
from app.repositories import dispatch_repository
from app.repositories.database import get_db_session
from app.services import batch_preview_service, dispatch_service
from app.services.batch_runner import BatchRunner

router = APIRouter(prefix="/api/batches", tags=["Lotes e Disparos"])


@router.post("/preview", response_model=BatchPreviewResponse)
def preview_batch(
    payload: BatchPreviewRequest,
    _auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
) -> BatchPreviewResponse:
    return batch_preview_service.build_batch_preview(
        db,
        request=payload,
        salesforce_mode=integrations.client_email.mode_name,
    )


_ALL_ROLES = (UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)


@router.post(
    "/execute",
    response_model=BatchProgressRead,
    status_code=202,
    dependencies=[Depends(rate_limit_dispatch)],
)
def execute_batch(
    payload: BatchExecuteRequest,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
    run_in_background: BatchRunner = Depends(get_batch_runner),
) -> BatchProgressRead:
    """Valida e registra o lote; o envio roda em segundo plano. Acompanhe por GET /{batch_id}."""
    if payload.allow_authorized_resend and auth.user.role not in (
        UserRole.ADMIN.value,
        UserRole.COORDENADOR.value,
    ):
        raise ForbiddenError("Apenas ADMIN ou COORDENADOR podem autorizar reenvio de item já tombado.")
    if (
        payload.authorization_type == AuthorizationType.MANUAL_EXCEPTION
        and auth.user.role not in (UserRole.ADMIN.value, UserRole.COORDENADOR.value)
    ):
        raise ForbiddenError("Exceção manual requer perfil COORDENADOR ou ADMIN.")

    job = dispatch_service.start_batch_dispatch(
        db, request=payload, actor=auth.user, ip_address=auth.ip_address
    )
    run_in_background(job, integrations.client_email)
    return dispatch_service.get_batch_progress(db, job.batch_id)


@router.get("/active", response_model=BatchProgressRead | None)
def get_active_batch(
    _auth: AuthContext = Depends(require_roles(*_ALL_ROLES)),
    db: Session = Depends(get_db_session),
) -> BatchProgressRead | None:
    """Lote em andamento, se houver: a tela retoma o acompanhamento depois de recarregar."""
    return dispatch_service.get_active_batch_progress(db)


@router.get("/dispatches", response_model=list[DispatchHistoryRead])
def list_dispatch_history(
    batch_id: UUID | None = Query(default=None),
    email_status: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    _auth: AuthContext = Depends(require_roles(*_ALL_ROLES)),
    db: Session = Depends(get_db_session),
) -> list[DispatchHistoryRead]:
    rows = dispatch_repository.list_dispatches(
        db, batch_id=batch_id, email_status=email_status, limit=limit
    )
    return [DispatchHistoryRead.model_validate(r) for r in rows]


# Declarada por último: "/{batch_id}" casaria com "/active" e "/dispatches".
@router.get("/{batch_id}", response_model=BatchProgressRead)
def get_batch_progress(
    batch_id: UUID,
    _auth: AuthContext = Depends(require_roles(*_ALL_ROLES)),
    db: Session = Depends(get_db_session),
) -> BatchProgressRead:
    return dispatch_service.get_batch_progress(db, batch_id)
