"""Serviço de retentativa (automática e manual) de falhas parciais de write-back."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config.constants import (
    SPREADSHEET_WRITEBACK_LOCK_KEY,
    WRITEBACK_AUTO_RETRY_INTERVAL_MINUTES,
)
from app.domain.enums import WritebackFailureState, WritebackStatus
from app.domain.exceptions import NotFoundError
from app.integrations.protocols import SpreadsheetProvider
from app.repositories import (
    audit_repository,
    onboarding_repository,
    settings_repository,
    writeback_repository,
)
from app.repositories.database import advisory_lock
from app.repositories.orm_models import DispatchModel, UserModel, WritebackFailureModel


def retry_single_failure(
    session: Session,
    *,
    failure: WritebackFailureModel,
    spreadsheets: SpreadsheetProvider,
    actor: UserModel | None,
    ip_address: str | None,
) -> WritebackFailureModel:
    """Retenta gravação na planilha para falha parcial sem nunca reenviar e-mail ao cliente."""
    settings_row = settings_repository.get_or_create_settings(session)
    dispatch = session.get(DispatchModel, failure.dispatch_id)
    now = datetime.now(timezone.utc)
    failure.attempts += 1
    if dispatch is not None:
        dispatch.writeback_attempts += 1

    try:
        spreadsheets.writeback_handoff_status(
            cnpj_normalized=failure.cnpj_normalized,
            order_number=failure.order_number,
            product=failure.product,
            target_status=failure.target_status,
            fill_handoff_date=settings_row.writeback_fill_handoff_date,
            handoff_date=now.date(),
        )
        failure.status = WritebackFailureState.RESOLVED.value
        failure.resolved_by_user_id = actor.id if actor else None
        failure.resolved_at = now
        failure.next_auto_retry_at = None
        failure.retry_history = [
            *list(failure.retry_history or []),
            {"attempt": failure.attempts, "at": now.isoformat(), "status": "RESOLVED"},
        ]
        if dispatch is not None:
            dispatch.writeback_status = WritebackStatus.SUCCESS.value
            dispatch.writeback_succeeded_at = now
            dispatch.last_error = None
        item = onboarding_repository.get_by_composite_key(
            session,
            cnpj_normalized=failure.cnpj_normalized,
            order_number=failure.order_number,
            product=failure.product,
        )
        if item is not None:
            item.spreadsheet_status = failure.target_status

        audit_repository.append_audit_log(
            session,
            event_type="WRITEBACK_RETRY_RESOLVED",
            actor_user_id=actor.id if actor else None,
            actor_name=actor.name if actor else "Agendador",
            actor_email=actor.email if actor else None,
            ip_address=ip_address,
            entity_type="writeback_failure",
            entity_id=str(failure.id),
            payload={
                "cnpj_normalized": failure.cnpj_normalized,
                "order_number": failure.order_number,
                "product": failure.product,
                "attempts": failure.attempts,
            },
        )
    except Exception as exc:
        failure.last_http_status = getattr(exc, "http_status", None)
        failure.last_error = str(exc)
        backoff_minutes = WRITEBACK_AUTO_RETRY_INTERVAL_MINUTES * min(failure.attempts, 6)
        failure.next_auto_retry_at = now + timedelta(minutes=backoff_minutes)
        failure.retry_history = [
            *list(failure.retry_history or []),
            {"attempt": failure.attempts, "at": now.isoformat(), "error": str(exc)},
        ]
        if dispatch is not None:
            dispatch.last_error = str(exc)
        audit_repository.append_audit_log(
            session,
            event_type="WRITEBACK_RETRY_FAILED",
            actor_user_id=actor.id if actor else None,
            actor_email=actor.email if actor else None,
            ip_address=ip_address,
            entity_type="writeback_failure",
            entity_id=str(failure.id),
            payload={"error": str(exc), "attempts": failure.attempts},
        )

    session.commit()
    session.refresh(failure)
    return failure


def retry_failure_by_id(
    session: Session,
    *,
    failure_id: UUID,
    spreadsheets: SpreadsheetProvider,
    actor: UserModel,
    ip_address: str | None,
) -> WritebackFailureModel:
    failure = writeback_repository.get_failure_by_id(session, failure_id)
    if failure is None:
        raise NotFoundError("Registro de falha de write-back não encontrado.")
    return retry_single_failure(
        session, failure=failure, spreadsheets=spreadsheets, actor=actor, ip_address=ip_address
    )


def retry_failures_batch(
    session: Session,
    *,
    failure_ids: list[UUID],
    spreadsheets: SpreadsheetProvider,
    actor: UserModel,
    ip_address: str | None,
) -> list[WritebackFailureModel]:
    failures = writeback_repository.get_failures_by_ids(session, failure_ids)
    if not failures:
        raise NotFoundError("Nenhuma falha de write-back encontrada para retentativa.")
    return [
        retry_single_failure(
            session, failure=f, spreadsheets=spreadsheets, actor=actor, ip_address=ip_address
        )
        for f in failures
    ]


def open_writeback_failure(
    session: Session, *, dispatch: DispatchModel, error: Exception
) -> WritebackFailureModel:
    """Marca o envio como falha de gravação e o coloca na fila de retentativas."""
    now = datetime.now(timezone.utc)
    dispatch.writeback_attempts += 1
    dispatch.writeback_status = WritebackStatus.FAILED.value
    dispatch.last_error = str(error)
    failure = WritebackFailureModel(
        dispatch_id=dispatch.id,
        cnpj_normalized=dispatch.cnpj_normalized,
        order_number=dispatch.order_number,
        product=dispatch.product,
        target_status=dispatch.target_status,
        status=WritebackFailureState.OPEN.value,
        attempts=1,
        last_http_status=getattr(error, "http_status", None),
        last_error=str(error),
        retry_history=[{"attempt": 1, "at": now.isoformat(), "error": str(error)}],
        next_auto_retry_at=now + timedelta(minutes=WRITEBACK_AUTO_RETRY_INTERVAL_MINUTES),
    )
    session.add(failure)
    return failure


def is_within_retry_window(now_local: time, *, window_start: str, window_end: str) -> bool:
    """Indica se `now_local` está na janela [início, fim), aceitando virada de meia-noite.

    Ex.: início 19:00 e fim 07:15 → vale das 19h até 07:14 do dia seguinte.
    """
    start = time.fromisoformat(window_start)
    end = time.fromisoformat(window_end)
    if start == end:
        return True
    if start < end:
        return start <= now_local < end
    return now_local >= start or now_local < end


def run_scheduled_writeback_retries(
    session: Session, *, spreadsheets: SpreadsheetProvider, app_timezone: str
) -> int:
    """Executa retentativa automática das falhas OPEN com backoff vencido.

    Só roda fora do expediente: da gravação diária na planilha até a sincronização da
    manhã. Assim uma falha das 19h não é retentada às 10h, com a equipe editando o arquivo.
    O botão "Tentar de novo" (manual) não tem essa restrição.
    """
    settings_row = settings_repository.get_or_create_settings(session)
    now_local = datetime.now(ZoneInfo(app_timezone)).time()
    if not is_within_retry_window(
        now_local, window_start=settings_row.writeback_cron_time, window_end=settings_row.sync_cron_time
    ):
        return 0

    # Mesma trava da gravação diária: as duas mexem no mesmo arquivo da planilha.
    with advisory_lock(session, SPREADSHEET_WRITEBACK_LOCK_KEY) as acquired:
        if not acquired:
            return 0
        return _retry_due_failures(session, spreadsheets=spreadsheets)


def _retry_due_failures(session: Session, *, spreadsheets: SpreadsheetProvider) -> int:
    now = datetime.now(timezone.utc)
    open_failures = writeback_repository.list_open_failures_due_for_retry(session)
    processed = 0
    for failure in open_failures:
        due_at = failure.next_auto_retry_at
        if due_at is not None:
            if due_at.tzinfo is None:
                due_at = due_at.replace(tzinfo=timezone.utc)
            if due_at > now:
                continue
        retry_single_failure(
            session, failure=failure, spreadsheets=spreadsheets, actor=None, ip_address=None
        )
        processed += 1
    return processed
