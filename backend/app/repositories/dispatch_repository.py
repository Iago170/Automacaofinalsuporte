"""Repositório de lotes, disparos e verificação de idempotência."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import BatchRunStatus, EmailDispatchStatus, EnvironmentMode, WritebackStatus
from app.repositories.orm_models import DispatchBatchModel, DispatchModel


def has_production_dispatch(
    session: Session, *, cnpj_normalized: str, order_number: str, product: str
) -> bool:
    """Verifica no PostgreSQL se (CNPJ + Pedido + Produto) já recebeu e-mail em PRODUÇÃO."""
    existing_id = session.scalar(
        select(DispatchModel.id)
        .where(
            DispatchModel.cnpj_normalized == cnpj_normalized,
            DispatchModel.order_number == order_number,
            DispatchModel.product == product,
            DispatchModel.environment_mode == EnvironmentMode.PRODUCTION.value,
            DispatchModel.email_status == EmailDispatchStatus.SENT.value,
        )
        .limit(1)
    )
    return existing_id is not None


def get_production_dispatched_keys(session: Session) -> set[tuple[str, str, str]]:
    """Retorna todas as chaves (CNPJ, Pedido, Produto) já tombadas em PRODUÇÃO."""
    rows = session.execute(
        select(
            DispatchModel.cnpj_normalized,
            DispatchModel.order_number,
            DispatchModel.product,
        ).where(
            DispatchModel.environment_mode == EnvironmentMode.PRODUCTION.value,
            DispatchModel.email_status == EmailDispatchStatus.SENT.value,
        )
    ).all()
    return {(r[0], r[1], r[2]) for r in rows}


def list_batches(session: Session, limit: int = 50) -> list[DispatchBatchModel]:
    return list(
        session.scalars(
            select(DispatchBatchModel).order_by(DispatchBatchModel.started_at.desc()).limit(limit)
        ).all()
    )


def get_running_batch(session: Session) -> DispatchBatchModel | None:
    return session.scalar(
        select(DispatchBatchModel).where(DispatchBatchModel.status == BatchRunStatus.RUNNING.value).limit(1)
    )


def list_batch_dispatches_in_order(session: Session, batch_id: UUID) -> list[DispatchModel]:
    """Disparos de um lote na ordem em que foram processados."""
    return list(
        session.scalars(
            select(DispatchModel)
            .where(DispatchModel.batch_id == batch_id)
            .order_by(DispatchModel.created_at.asc())
        ).all()
    )


def mark_running_batches_interrupted(session: Session, *, message: str) -> int:
    """Encerra lotes que ficaram RUNNING porque o processo que os executava parou."""
    stuck = list(
        session.scalars(
            select(DispatchBatchModel).where(DispatchBatchModel.status == BatchRunStatus.RUNNING.value)
        ).all()
    )
    now = datetime.now(timezone.utc)
    for batch in stuck:
        batch.status = BatchRunStatus.INTERRUPTED.value
        batch.failure_message = message
        batch.finished_at = now
    return len(stuck)


def list_dispatches(
    session: Session,
    *,
    batch_id: UUID | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    email_status: str | None = None,
    limit: int = 200,
) -> list[DispatchModel]:
    stmt = select(DispatchModel)
    if batch_id is not None:
        stmt = stmt.where(DispatchModel.batch_id == batch_id)
    if start_at is not None:
        stmt = stmt.where(DispatchModel.created_at >= start_at)
    if end_at is not None:
        stmt = stmt.where(DispatchModel.created_at <= end_at)
    if email_status:
        stmt = stmt.where(DispatchModel.email_status == email_status)
    stmt = stmt.order_by(DispatchModel.created_at.desc()).limit(limit)
    return list(session.scalars(stmt).all())


def list_pending_spreadsheet_writebacks(session: Session) -> list[DispatchModel]:
    """Envios de PRODUÇÃO com e-mail enviado aguardando a gravação diária na planilha."""
    return list(
        session.scalars(
            select(DispatchModel)
            .where(
                DispatchModel.environment_mode == EnvironmentMode.PRODUCTION.value,
                DispatchModel.email_status == EmailDispatchStatus.SENT.value,
                DispatchModel.writeback_status == WritebackStatus.PENDING.value,
            )
            .order_by(DispatchModel.sent_at.asc())
        ).all()
    )
