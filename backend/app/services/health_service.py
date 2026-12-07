"""Serviço de observabilidade e saúde em tempo real das integrações."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config.settings import Settings
from app.domain.enums import EnvironmentMode
from app.domain.schemas import HealthOverviewResponse, IntegrationHealthItem, SyncRunRead
from app.integrations.factory import IntegrationBundle
from app.repositories import settings_repository, sync_repository


def collect_health_overview(
    session: Session,
    *,
    settings: Settings,
    integrations: IntegrationBundle,
    scheduler_jobs: list[dict[str, str]],
) -> HealthOverviewResponse:
    items: list[IntegrationHealthItem] = []

    try:
        session.execute(text("SELECT 1"))
        items.append(IntegrationHealthItem(name="PostgreSQL", status="OK", detail="Conexão ativa"))
    except Exception as exc:
        items.append(IntegrationHealthItem(name="PostgreSQL", status="ERROR", detail=str(exc)))

    sf_status, sf_detail = integrations.crm_contacts.health_check()
    items.append(
        IntegrationHealthItem(
            name="Salesforce API",
            status=sf_status,
            detail=sf_detail,
            mode=settings.salesforce_mode,
        )
    )

    sp_status, sp_detail = integrations.spreadsheets.health_check()
    items.append(
        IntegrationHealthItem(
            name="Planilhas (SharePoint / Local)",
            status=sp_status,
            detail=sp_detail,
            mode=settings.spreadsheet_source,
        )
    )

    mail_status, mail_detail = integrations.daily_mail.health_check()
    items.append(
        IntegrationHealthItem(
            name="Microsoft Graph Mail",
            status=mail_status,
            detail=mail_detail,
            mode=settings.graph_mail_mode,
        )
    )

    overall = "ERROR" if any(i.status == "ERROR" for i in items) else "OK"
    settings_row = settings_repository.get_or_create_settings(session)
    latest_sync = sync_repository.get_latest_sync_run(session)

    return HealthOverviewResponse(
        overall_status=overall,
        environment_mode=EnvironmentMode(settings_row.environment_mode),
        salesforce_mode=settings.salesforce_mode,
        spreadsheet_source=settings.spreadsheet_source,
        integrations=items,
        last_sync=SyncRunRead.model_validate(latest_sync) if latest_sync else None,
        scheduler_jobs=scheduler_jobs,
    )
