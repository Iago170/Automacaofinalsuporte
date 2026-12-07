"""Rotas do Relatório Diário (Graph Mail ao coordenador) e exportação CSV."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_integrations_dep, require_roles
from app.domain.enums import TriggerType, UserRole
from app.domain.schemas import DailyReportRead
from app.integrations.factory import IntegrationBundle
from app.repositories import report_repository
from app.repositories.database import get_db_session
from app.services import report_service

router = APIRouter(prefix="/api/daily-reports", tags=["Relatório Diário"])


@router.get("", response_model=list[DailyReportRead])
def list_daily_reports(
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> list[DailyReportRead]:
    rows = report_repository.list_daily_reports(db)
    return [DailyReportRead.model_validate(r) for r in rows]


@router.post("/send-now", response_model=DailyReportRead)
def send_daily_report_now(
    report_date: date | None = Query(default=None),
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
) -> DailyReportRead:
    report = report_service.generate_and_send_daily_report(
        db,
        daily_mail=integrations.daily_mail,
        trigger_type=TriggerType.MANUAL,
        report_date=report_date,
        actor=auth.user,
        ip_address=auth.ip_address,
    )
    return DailyReportRead.model_validate(report)


@router.get("/export-csv")
def export_csv(
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> Response:
    csv_content = report_service.export_dispatches_csv(db)
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="relatorio_tombamentos.csv"'},
    )
