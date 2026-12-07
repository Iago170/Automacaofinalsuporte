"""Rotas de configurações operacionais, template e trava TEST <-> PRODUCTION."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, require_roles
from app.domain.enums import UserRole
from app.domain.schemas import (
    EnvironmentSwitchRequest,
    SystemSettingsRead,
    SystemSettingsUpdate,
)
from app.repositories import settings_repository
from app.repositories.database import get_db_session
from app.scheduler.jobs import reschedule_cron_jobs
from app.services import settings_service

router = APIRouter(prefix="/api/settings", tags=["Configurações"])


@router.get("", response_model=SystemSettingsRead)
def get_system_settings(
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> SystemSettingsRead:
    row = settings_repository.get_or_create_settings(db)
    db.commit()
    return SystemSettingsRead.model_validate(row)


@router.put("", response_model=SystemSettingsRead)
def update_system_settings(
    payload: SystemSettingsUpdate,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR)),
    db: Session = Depends(get_db_session),
) -> SystemSettingsRead:
    updated = settings_service.update_settings(
        db, payload=payload, actor=auth.user, ip_address=auth.ip_address
    )
    reschedule_cron_jobs(
        sync_cron_time=updated.sync_cron_time,
        daily_report_cron_time=updated.daily_report_cron_time,
        writeback_cron_time=updated.writeback_cron_time,
    )
    return SystemSettingsRead.model_validate(updated)


@router.post("/switch-environment", response_model=SystemSettingsRead)
def switch_environment(
    payload: EnvironmentSwitchRequest,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db_session),
) -> SystemSettingsRead:
    updated = settings_service.switch_environment_mode(
        db, payload=payload, actor=auth.user, ip_address=auth.ip_address
    )
    return SystemSettingsRead.model_validate(updated)
