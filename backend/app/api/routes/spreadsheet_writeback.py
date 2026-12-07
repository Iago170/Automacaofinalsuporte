"""Rotas da gravação diária em lote na planilha (status e execução manual)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_integrations_dep, require_roles
from app.config.settings import Settings, get_settings
from app.domain.enums import TriggerType, UserRole
from app.domain.schemas import SpreadsheetWritebackRunResult, SpreadsheetWritebackStatus
from app.integrations.factory import IntegrationBundle
from app.repositories import settings_repository
from app.repositories.database import get_db_session
from app.scheduler.jobs import SPREADSHEET_WRITEBACK_JOB_ID, get_next_run_time
from app.services import spreadsheet_writeback_service

router = APIRouter(prefix="/api/spreadsheet-writeback", tags=["Gravação na planilha"])


@router.get("/status", response_model=SpreadsheetWritebackStatus)
def get_writeback_status(
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> SpreadsheetWritebackStatus:
    cfg = settings_repository.get_or_create_settings(db)
    return SpreadsheetWritebackStatus(
        pending_count=spreadsheet_writeback_service.count_pending_writebacks(db),
        scheduled_time=cfg.writeback_cron_time,
        next_run_at=get_next_run_time(SPREADSHEET_WRITEBACK_JOB_ID),
    )


@router.post("/run", response_model=SpreadsheetWritebackRunResult)
def run_writeback_now(
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR)),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
) -> SpreadsheetWritebackRunResult:
    """Antecipa a gravação do dia (ex.: equipe já saiu). Só coordenação/admin: mexe no arquivo de todos."""
    summary = spreadsheet_writeback_service.run_pending_writebacks(
        db,
        spreadsheets=integrations.spreadsheets,
        trigger_type=TriggerType.MANUAL,
        app_timezone=settings.app_timezone,
        actor=auth.user,
        ip_address=auth.ip_address,
    )
    return SpreadsheetWritebackRunResult(
        pending=summary.pending, written=summary.written, failed=summary.failed, error=summary.error
    )
