"""Repositório de relatórios diários enviados ao coordenador."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.repositories.orm_models import DailyReportModel


def list_daily_reports(session: Session, limit: int = 30) -> list[DailyReportModel]:
    return list(
        session.scalars(
            select(DailyReportModel)
            .order_by(DailyReportModel.report_date.desc(), DailyReportModel.created_at.desc())
            .limit(limit)
        ).all()
    )
