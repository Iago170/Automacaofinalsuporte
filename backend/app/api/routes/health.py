"""Rotas de saúde das integrações (pública leve + detalhada autenticada)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_integrations_dep, require_roles
from app.config.settings import Settings, get_settings
from app.domain.enums import UserRole
from app.domain.schemas import HealthOverviewResponse
from app.integrations.factory import IntegrationBundle
from app.repositories.database import get_db_session
from app.scheduler.jobs import list_scheduler_jobs
from app.services import health_service

router = APIRouter(prefix="/api/health", tags=["Observabilidade"])


@router.get("/live")
def liveness_probe() -> dict[str, str]:
    return {"status": "ok"}


@router.get("", response_model=HealthOverviewResponse)
def health_overview(
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
) -> HealthOverviewResponse:
    return health_service.collect_health_overview(
        db,
        settings=settings,
        integrations=integrations,
        scheduler_jobs=list_scheduler_jobs(),
    )
