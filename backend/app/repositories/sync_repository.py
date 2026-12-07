"""Repositório do histórico de execuções de sincronização."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import SyncStatus, TriggerType
from app.repositories.orm_models import SyncRunModel


def create_sync_run(
    session: Session, *, trigger_type: TriggerType, triggered_by_user_id: UUID | None
) -> SyncRunModel:
    run = SyncRunModel(
        trigger_type=trigger_type.value,
        triggered_by_user_id=triggered_by_user_id,
        status=SyncStatus.RUNNING.value,
    )
    session.add(run)
    session.flush()
    return run


def finish_sync_run(
    session: Session,
    run: SyncRunModel,
    *,
    status: SyncStatus,
    total_implantacao_rows: int = 0,
    total_volumetria_rows: int = 0,
    ready_count: int = 0,
    standby_count: int = 0,
    manual_required_count: int = 0,
    blocked_count: int = 0,
    skipped_count: int = 0,
    source_metadata: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> SyncRunModel:
    run.status = status.value
    run.total_implantacao_rows = total_implantacao_rows
    run.total_volumetria_rows = total_volumetria_rows
    run.ready_count = ready_count
    run.standby_count = standby_count
    run.manual_required_count = manual_required_count
    run.blocked_count = blocked_count
    run.skipped_count = skipped_count
    if source_metadata is not None:
        run.source_metadata = source_metadata
    run.error_message = error_message
    run.finished_at = datetime.now(timezone.utc)
    session.flush()
    return run


def get_latest_sync_run(session: Session) -> SyncRunModel | None:
    return session.scalar(select(SyncRunModel).order_by(SyncRunModel.started_at.desc()).limit(1))
