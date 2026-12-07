"""Gravação diária em lote dos tombamentos na planilha de implantação.

Por quê: a planilha é editada por mais de 10 pessoas durante o dia. Gravar a cada envio
(baixar o arquivo inteiro, alterar e subir) causava bloqueios (HTTP 423) e risco de
sobrescrever edições. Os envios de PRODUÇÃO ficam PENDING e esta rotina grava todos de
uma vez, no horário configurado (padrão 19:00) ou quando a coordenação pede "Gravar agora".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config.constants import (
    AUDIT_EVENT_SPREADSHEET_WRITEBACK_RUN,
    SPREADSHEET_WRITEBACK_LOCK_KEY,
)
from app.config.logging import get_logger
from app.domain.enums import TriggerType, WritebackStatus
from app.domain.exceptions import DomainError
from app.integrations.excel_writeback import PROTECTED_ROW_MESSAGE, WRITEBACK_PROTECTED_ROW
from app.integrations.protocols import SpreadsheetProvider, WritebackEntry
from app.repositories import (
    audit_repository,
    dispatch_repository,
    onboarding_repository,
    settings_repository,
)
from app.repositories.database import advisory_lock
from app.repositories.orm_models import DispatchModel, UserModel
from app.services.writeback_service import open_writeback_failure

_logger = get_logger(__name__)

ROW_NOT_FOUND_MESSAGE = "Linha não encontrada na planilha (CNPJ + Pedido + Produto)."


@dataclass(slots=True)
class WritebackRunSummary:
    pending: int
    written: int
    failed: int
    error: str | None = None


def count_pending_writebacks(session: Session) -> int:
    return len(dispatch_repository.list_pending_spreadsheet_writebacks(session))


def run_pending_writebacks(
    session: Session,
    *,
    spreadsheets: SpreadsheetProvider,
    trigger_type: TriggerType,
    app_timezone: str,
    actor: UserModel | None = None,
    ip_address: str | None = None,
) -> WritebackRunSummary:
    """Grava todos os envios pendentes numa única leitura/escrita da planilha."""
    with advisory_lock(session, SPREADSHEET_WRITEBACK_LOCK_KEY) as acquired:
        if not acquired:
            raise DomainError(
                "A planilha já está sendo gravada neste momento. Aguarde alguns minutos.",
                status_code=409,
                error_code="WRITEBACK_IN_PROGRESS",
            )
        pending = dispatch_repository.list_pending_spreadsheet_writebacks(session)
        summary = _write_pending(session, pending, spreadsheets=spreadsheets, app_timezone=app_timezone)
        _audit_run(session, summary, trigger_type=trigger_type, actor=actor, ip_address=ip_address)
        session.commit()
        return summary


def _write_pending(
    session: Session,
    pending: list[DispatchModel],
    *,
    spreadsheets: SpreadsheetProvider,
    app_timezone: str,
) -> WritebackRunSummary:
    if not pending:
        return WritebackRunSummary(pending=0, written=0, failed=0)

    settings_row = settings_repository.get_or_create_settings(session)
    entries = [_entry_for(dispatch, app_timezone) for dispatch in pending]
    try:
        updated_per_entry = spreadsheets.writeback_handoff_statuses(
            entries, fill_handoff_date=settings_row.writeback_fill_handoff_date
        )
    except Exception as exc:  # noqa: BLE001 — qualquer falha de arquivo/rede vira fila de retentativa
        _logger.error("spreadsheet_writeback_run_failed", pending=len(pending), error=str(exc))
        for dispatch in pending:
            open_writeback_failure(session, dispatch=dispatch, error=exc)
        return WritebackRunSummary(pending=len(pending), written=0, failed=len(pending), error=str(exc))

    written = 0
    for dispatch, updated_rows in zip(pending, updated_per_entry, strict=True):
        if updated_rows > 0:
            _mark_written(session, dispatch)
            written += 1
        elif updated_rows == WRITEBACK_PROTECTED_ROW:
            open_writeback_failure(session, dispatch=dispatch, error=DomainError(PROTECTED_ROW_MESSAGE))
        else:
            open_writeback_failure(session, dispatch=dispatch, error=DomainError(ROW_NOT_FOUND_MESSAGE))
    return WritebackRunSummary(pending=len(pending), written=written, failed=len(pending) - written)


def _entry_for(dispatch: DispatchModel, app_timezone: str) -> WritebackEntry:
    return WritebackEntry(
        cnpj_normalized=dispatch.cnpj_normalized,
        order_number=dispatch.order_number,
        product=dispatch.product,
        target_status=dispatch.target_status,
        handoff_date=_local_send_date(dispatch, app_timezone),
    )


def _local_send_date(dispatch: DispatchModel, app_timezone: str) -> date:
    # "Data Tombamento" é a data do ENVIO no fuso da empresa, não a da gravação:
    # um envio às 22h de Brasília já é o dia seguinte em UTC.
    sent_at = dispatch.sent_at or datetime.now(timezone.utc)
    if sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)
    return sent_at.astimezone(ZoneInfo(app_timezone)).date()


def _mark_written(session: Session, dispatch: DispatchModel) -> None:
    dispatch.writeback_attempts += 1
    dispatch.writeback_status = WritebackStatus.SUCCESS.value
    dispatch.writeback_succeeded_at = datetime.now(timezone.utc)
    dispatch.last_error = None
    item = onboarding_repository.get_by_composite_key(
        session,
        cnpj_normalized=dispatch.cnpj_normalized,
        order_number=dispatch.order_number,
        product=dispatch.product,
    )
    if item is not None:
        item.spreadsheet_status = dispatch.target_status


def _audit_run(
    session: Session,
    summary: WritebackRunSummary,
    *,
    trigger_type: TriggerType,
    actor: UserModel | None,
    ip_address: str | None,
) -> None:
    audit_repository.append_audit_log(
        session,
        event_type=AUDIT_EVENT_SPREADSHEET_WRITEBACK_RUN,
        actor_user_id=actor.id if actor else None,
        actor_oid=actor.microsoft_oid if actor else None,
        actor_name=actor.name if actor else "Agendador",
        actor_email=actor.email if actor else None,
        ip_address=ip_address,
        entity_type="spreadsheet",
        payload={
            "trigger_type": trigger_type.value,
            "pending": summary.pending,
            "written": summary.written,
            "failed": summary.failed,
            "error": summary.error,
        },
    )
