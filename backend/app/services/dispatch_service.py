"""Serviço de execução isolada de lotes de tombamento com idempotência e falha parcial."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config.logging import get_logger
from app.domain.enums import (
    AuthorizationType,
    BatchRunStatus,
    EmailDispatchStatus,
    EnvironmentMode,
    OperationalStatus,
    WritebackStatus,
)
from app.domain.exceptions import ConflictError, DomainError, EmailValidationError, NotFoundError
from app.domain.schemas import (
    BatchExecuteRequest,
    BatchExecuteResponse,
    BatchProgressRead,
    DispatchResultItem,
)
from app.integrations.protocols import ClientEmailProvider, EmailSendRequest
from app.repositories import (
    audit_repository,
    dispatch_repository,
    onboarding_repository,
    settings_repository,
)
from app.repositories.orm_models import (
    DispatchBatchModel,
    DispatchModel,
    OnboardingItemModel,
    SystemSettingsModel,
    UserModel,
)
from app.services.batch_preview_service import is_protected_item
from app.services.email_renderer import render_client_handoff_email
from app.services.email_template_security import sanitize_body_template, validate_subject_template

_logger = get_logger(__name__)


def _validate_batch_preconditions(
    request: BatchExecuteRequest,
    items: list[OnboardingItemModel],
    settings_row: SystemSettingsModel,
) -> None:
    if len(request.item_ids) > settings_row.max_batch_size:
        raise DomainError(
            f"Lote excede o limite máximo configurado de {settings_row.max_batch_size} itens."
        )
    if len(items) != len(set(request.item_ids)):
        raise NotFoundError("Um ou mais itens selecionados não foram encontrados.")

    has_exception_items = any(
        item.operational_status != OperationalStatus.READY_FOR_HANDOFF.value for item in items
    )
    if has_exception_items and request.authorization_type == AuthorizationType.STANDARD:
        raise DomainError(
            "Existem itens fora da fila padrão; selecione autorização do coordenador ou exceção manual com motivo."
        )
    if request.authorization_type != AuthorizationType.STANDARD and not (request.reason or "").strip():
        raise DomainError("Informe o motivo da autorização para disparos fora do critério padrão.")
    # Modelo inválido no banco (alterado por fora da tela): recusa o lote inteiro antes de
    # começar, em vez de registrar a mesma falha item a item.
    validate_subject_template(settings_row.email_subject_template)
    sanitize_body_template(settings_row.email_body_template)


def _resolve_performed_by(
    request: BatchExecuteRequest, actor: UserModel, env_mode: EnvironmentMode
) -> str:
    """Nome de quem realizou o tombamento, gravado na auditoria do lote.

    PRODUÇÃO: sempre o usuário autenticado; o valor enviado pelo cliente é ignorado para
    que ninguém registre um lote em nome de outra pessoa. TESTE (homologação): o nome é
    digitado na confirmação, porque os testes costumam usar contas compartilhadas.
    O usuário autenticado continua gravado como actor do evento nos dois casos.
    """
    if env_mode == EnvironmentMode.PRODUCTION:
        return actor.name
    typed_name = (request.performed_by_name or "").strip()
    if not typed_name:
        raise DomainError("Modo homologação: informe o nome de quem está realizando o tombamento.")
    return typed_name


@dataclass(frozen=True, slots=True)
class BatchJob:
    """O que a execução em segundo plano precisa para processar um lote já registrado."""

    batch_id: UUID
    request: BatchExecuteRequest
    actor_id: UUID
    performed_by: str
    ip_address: str | None


def start_batch_dispatch(
    session: Session,
    *,
    request: BatchExecuteRequest,
    actor: UserModel,
    ip_address: str | None,
) -> BatchJob:
    """Valida o lote e o registra como RUNNING. Nenhum e-mail sai aqui.

    Os erros de validação voltam na hora para a tela; o envio em si roda depois, em
    segundo plano (run_batch_dispatch), para não depender da conexão HTTP ficar aberta.
    """
    settings_row = settings_repository.get_or_create_settings(session)
    items = onboarding_repository.get_items_by_ids(session, request.item_ids)
    _validate_batch_preconditions(request, items, settings_row)
    env_mode = EnvironmentMode(settings_row.environment_mode)
    performed_by = _resolve_performed_by(request, actor, env_mode)
    _raise_if_batch_running(session)

    batch = DispatchBatchModel(
        triggered_by_user_id=actor.id,
        environment_mode=env_mode.value,
        authorization_type=request.authorization_type.value,
        reason=request.reason,
        notes=request.notes,
        total_items=len(items),
        status=BatchRunStatus.RUNNING.value,
    )
    session.add(batch)
    try:
        session.commit()
    except IntegrityError:
        # Outro lote foi registrado entre a checagem e o commit (índice de um RUNNING por vez).
        session.rollback()
        _raise_if_batch_running(session)
        raise
    return BatchJob(
        batch_id=batch.id,
        request=request,
        actor_id=actor.id,
        performed_by=performed_by,
        ip_address=ip_address,
    )


def _raise_if_batch_running(session: Session) -> None:
    running = dispatch_repository.get_running_batch(session)
    if running is None:
        return
    processed = _processed_count(running)
    raise ConflictError(
        f"Já existe um lote em andamento ({processed} de {running.total_items} processados). "
        "Aguarde ele terminar para enviar outro."
    )


def run_batch_dispatch(
    session: Session,
    job: BatchJob,
    *,
    client_email_provider: ClientEmailProvider,
) -> None:
    """Processa item a item um lote RUNNING, gravando o progresso a cada item.

    Falha de um item não interrompe o lote (fica registrada no item). Um erro inesperado
    encerra o lote como FAILED: o que já foi enviado continua registrado e protegido pela
    idempotência, então reenviar o mesmo lote não duplica e-mails em PRODUÇÃO.
    """
    batch = session.get(DispatchBatchModel, job.batch_id)
    if batch is None or batch.status != BatchRunStatus.RUNNING.value:
        _logger.warning("batch_job_skipped_not_running", batch_id=str(job.batch_id))
        return
    actor = session.get(UserModel, job.actor_id)
    if actor is None:
        _finish_batch_as_failed(session, batch, "Usuário que iniciou o lote não foi encontrado.")
        return

    exception_snapshot: list[dict[str, str]] = []
    try:
        settings_snapshot = _detached_settings_snapshot(session)
        if settings_snapshot.environment_mode != batch.environment_mode:
            raise DomainError(
                "O ambiente (Teste/Produção) mudou antes do lote começar. Nenhum e-mail foi enviado."
            )
        env_mode = EnvironmentMode(batch.environment_mode)
        items = onboarding_repository.get_items_by_ids(session, job.request.item_ids)
        # Capturado antes do processamento: cada item tombado passa a DISPATCHED no loop.
        exception_snapshot = [
            {
                "item_id": str(item.id),
                "order_number": item.order_number,
                "product": item.product,
                "operational_status": item.operational_status,
            }
            for item in items
            if item.operational_status != OperationalStatus.READY_FOR_HANDOFF.value
        ]
        for item in items:
            item_result = _process_single_item(
                session,
                batch=batch,
                item=item,
                request=job.request,
                settings_row=settings_snapshot,
                env_mode=env_mode,
                actor=actor,
                client_email_provider=client_email_provider,
                ip_address=job.ip_address,
            )
            _count_item_result(batch, item_result)
            session.commit()
    except Exception as exc:
        session.rollback()
        _logger.error("batch_job_failed", batch_id=str(batch.id), error=str(exc))
        message = str(exc) if isinstance(exc, DomainError) else (
            "Erro inesperado no meio do lote. Os itens já processados estão registrados; "
            "os demais não foram enviados."
        )
        batch.status = BatchRunStatus.FAILED.value
        batch.failure_message = message
    else:
        batch.status = BatchRunStatus.COMPLETED.value

    batch.finished_at = datetime.now(timezone.utc)
    audit_repository.append_audit_log(
        session,
        event_type="BATCH_EXECUTED" if batch.status == BatchRunStatus.COMPLETED.value else "BATCH_FAILED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=job.ip_address,
        entity_type="dispatch_batch",
        entity_id=str(batch.id),
        payload={
            "environment_mode": batch.environment_mode,
            "performed_by": job.performed_by,
            "authorization_type": job.request.authorization_type.value,
            "authorization_reason": job.request.reason,
            "notes": job.request.notes,
            "actor_role": actor.role,
            "exception_item_count": len(exception_snapshot),
            "exception_items": exception_snapshot,
            "total_items": batch.total_items,
            "success_count": batch.success_count,
            "partial_failure_count": batch.partial_failure_count,
            "skipped_idempotent": batch.skipped_idempotent,
            "error_count": batch.error_count,
            "status": batch.status,
            "failure_message": batch.failure_message,
        },
    )
    session.commit()


def _finish_batch_as_failed(session: Session, batch: DispatchBatchModel, message: str) -> None:
    batch.status = BatchRunStatus.FAILED.value
    batch.failure_message = message
    batch.finished_at = datetime.now(timezone.utc)
    session.commit()


def _detached_settings_snapshot(session: Session) -> SystemSettingsModel:
    """Cópia das Configurações fora da sessão, fixa durante todo o lote.

    O commit após cada item expira os objetos da sessão; sem a cópia, uma troca de
    Teste para Produção no meio do lote faria os itens seguintes irem para clientes
    reais com o lote registrado como teste.
    """
    row = settings_repository.get_or_create_settings(session)
    session.refresh(row)
    values = {attr.key: getattr(row, attr.key) for attr in sa_inspect(SystemSettingsModel).column_attrs}
    return SystemSettingsModel(**values)


def _count_item_result(batch: DispatchBatchModel, item_result: DispatchResultItem) -> None:
    if item_result.skipped_reason:
        batch.skipped_idempotent += 1
    elif item_result.email_status == EmailDispatchStatus.FAILED:
        batch.error_count += 1
    elif item_result.writeback_status == WritebackStatus.FAILED:
        batch.partial_failure_count += 1
    else:
        batch.success_count += 1


def _processed_count(batch: DispatchBatchModel) -> int:
    return batch.success_count + batch.partial_failure_count + batch.skipped_idempotent + batch.error_count


def build_batch_progress(session: Session, batch: DispatchBatchModel) -> BatchProgressRead:
    """Andamento do lote; a lista de resultados só vem quando ele terminou."""
    finished = batch.status != BatchRunStatus.RUNNING.value
    triggered_by = session.get(UserModel, batch.triggered_by_user_id)
    return BatchProgressRead(
        batch_id=batch.id,
        status=BatchRunStatus(batch.status),
        environment_mode=EnvironmentMode(batch.environment_mode),
        triggered_by_name=triggered_by.name if triggered_by else None,
        total_items=batch.total_items,
        processed_count=_processed_count(batch),
        success_count=batch.success_count,
        partial_failure_count=batch.partial_failure_count,
        skipped_idempotent=batch.skipped_idempotent,
        error_count=batch.error_count,
        failure_message=batch.failure_message,
        started_at=batch.started_at,
        finished_at=batch.finished_at,
        results=_batch_results(session, batch.id) if finished else [],
    )


def get_batch_progress(session: Session, batch_id: UUID) -> BatchProgressRead:
    batch = session.get(DispatchBatchModel, batch_id)
    if batch is None:
        raise NotFoundError("Lote não encontrado.")
    return build_batch_progress(session, batch)


def get_active_batch_progress(session: Session) -> BatchProgressRead | None:
    running = dispatch_repository.get_running_batch(session)
    return build_batch_progress(session, running) if running else None


def _batch_results(session: Session, batch_id: UUID) -> list[DispatchResultItem]:
    results: list[DispatchResultItem] = []
    for row in dispatch_repository.list_batch_dispatches_in_order(session, batch_id):
        is_skipped = row.email_status == EmailDispatchStatus.SKIPPED.value
        is_failed = row.email_status == EmailDispatchStatus.FAILED.value
        results.append(
            DispatchResultItem(
                item_id=row.onboarding_item_id,
                cnpj_normalized=row.cnpj_normalized,
                order_number=row.order_number,
                product=row.product,
                client_name=row.client_name,
                email_status=EmailDispatchStatus(row.email_status),
                writeback_status=WritebackStatus(row.writeback_status),
                salesforce_message_id=row.salesforce_message_id,
                recipient_email=row.recipient_email,
                error_message=row.last_error if is_failed else None,
                skipped_reason=row.last_error if is_skipped else None,
            )
        )
    return results


def execute_batch_dispatch(
    session: Session,
    *,
    request: BatchExecuteRequest,
    actor: UserModel,
    client_email_provider: ClientEmailProvider,
    ip_address: str | None,
) -> BatchExecuteResponse:
    """Registra e processa o lote na mesma chamada (rotinas internas e testes).

    A API não usa este caminho: ela devolve o lote na hora e processa em segundo plano.
    """
    job = start_batch_dispatch(session, request=request, actor=actor, ip_address=ip_address)
    run_batch_dispatch(session, job, client_email_provider=client_email_provider)
    progress = get_batch_progress(session, job.batch_id)
    return BatchExecuteResponse(
        batch_id=progress.batch_id,
        environment_mode=progress.environment_mode,
        total_items=progress.total_items,
        success_count=progress.success_count,
        partial_failure_count=progress.partial_failure_count,
        skipped_idempotent=progress.skipped_idempotent,
        error_count=progress.error_count,
        results=progress.results,
    )


def _process_single_item(
    session: Session,
    *,
    batch: DispatchBatchModel,
    item: OnboardingItemModel,
    request: BatchExecuteRequest,
    settings_row: SystemSettingsModel,
    env_mode: EnvironmentMode,
    actor: UserModel,
    client_email_provider: ClientEmailProvider,
    ip_address: str | None,
) -> DispatchResultItem:
    """Processa um único item (CNPJ + Pedido + Produto) isolando erros de API/planilha."""
    if is_protected_item(item):
        return _record_terminal_dispatch(
            session, batch=batch, item=item, env_mode=env_mode, request=request, actor=actor,
            recipient=item.salesforce_contact_email or "", subject="", body="",
            target_status=item.spreadsheet_status, email_status=EmailDispatchStatus.SKIPPED,
            error_message=f"Status protegido '{item.spreadsheet_status}' não pode ser alterado pela automação.",
            is_skipped=True,
        )

    is_already_sent = (
        env_mode == EnvironmentMode.PRODUCTION
        and dispatch_repository.has_production_dispatch(
            session, cnpj_normalized=item.cnpj_normalized, order_number=item.order_number, product=item.product
        )
    )
    if is_already_sent and not request.allow_authorized_resend:
        return _record_terminal_dispatch(
            session, batch=batch, item=item, env_mode=env_mode, request=request, actor=actor,
            recipient=item.salesforce_contact_email or "", subject="", body="",
            target_status=item.spreadsheet_status, email_status=EmailDispatchStatus.SKIPPED,
            error_message="Idempotência: (CNPJ + Pedido + Produto) já tombado anteriormente em PRODUÇÃO.",
            is_skipped=True,
        )

    try:
        rendered = render_client_handoff_email(item, settings_row)
    except EmailValidationError as exc:
        return _record_terminal_dispatch(
            session, batch=batch, item=item, env_mode=env_mode, request=request, actor=actor,
            recipient=item.salesforce_contact_email or "", subject=settings_row.email_subject_template,
            body="", target_status=settings_row.target_finalized_status,
            email_status=EmailDispatchStatus.FAILED, error_message=str(exc), is_skipped=False,
        )

    try:
        send_result = client_email_provider.send_handoff_email(
            EmailSendRequest(
                recipient_email=rendered.effective_recipient,
                subject=rendered.subject,
                html_body=rendered.html_body,
                cnpj_normalized=item.cnpj_normalized,
                order_number=item.order_number,
                product=item.product,
            )
        )
    except Exception as exc:
        _logger.error(
            "salesforce_dispatch_failed",
            cnpj=item.cnpj_normalized,
            order=item.order_number,
            product=item.product,
            error=str(exc),
        )
        return _record_terminal_dispatch(
            session, batch=batch, item=item, env_mode=env_mode, request=request, actor=actor,
            recipient=rendered.effective_recipient, subject=rendered.subject, body=rendered.html_body,
            target_status=settings_row.target_finalized_status, email_status=EmailDispatchStatus.FAILED,
            error_message=str(exc), is_skipped=False,
        )

    now = datetime.now(timezone.utc)
    dispatch = DispatchModel(
        batch_id=batch.id,
        onboarding_item_id=item.id,
        cnpj_normalized=item.cnpj_normalized,
        order_number=item.order_number,
        product=item.product,
        client_name=item.client_name,
        environment_mode=env_mode.value,
        authorization_type=request.authorization_type.value,
        authorization_reason=request.reason,
        authorization_notes=request.notes,
        is_authorized_resend=bool(is_already_sent and request.allow_authorized_resend),
        previous_status=item.spreadsheet_status,
        target_status=settings_row.target_finalized_status,
        recipient_email=rendered.effective_recipient,
        original_client_email=rendered.original_client_email,
        email_subject=rendered.subject,
        email_body_snapshot=rendered.html_body,
        salesforce_message_id=send_result.provider_message_id,
        email_status=EmailDispatchStatus.SENT.value,
        writeback_status=WritebackStatus.PENDING.value,
        writeback_attempts=0,
        triggered_by_user_id=actor.id,
        sent_at=now,
    )
    session.add(dispatch)
    if env_mode == EnvironmentMode.PRODUCTION:
        item.operational_status = OperationalStatus.DISPATCHED.value
        item.deferred_for_date = None
    session.commit()

    if env_mode == EnvironmentMode.TEST:
        dispatch.writeback_status = WritebackStatus.NOT_APPLICABLE.value
        _append_item_audit(session, dispatch, actor, ip_address, event_type="ITEM_DISPATCHED_TEST")
        session.commit()
        return DispatchResultItem(
            item_id=item.id,
            cnpj_normalized=item.cnpj_normalized,
            order_number=item.order_number,
            product=item.product,
            client_name=item.client_name,
            email_status=EmailDispatchStatus.SENT,
            writeback_status=WritebackStatus.NOT_APPLICABLE,
            salesforce_message_id=send_result.provider_message_id,
            recipient_email=rendered.effective_recipient,
        )

    # A planilha NÃO é gravada aqui: é editada por várias pessoas ao longo do dia. O item
    # fica PENDING e a rotina diária (horário em Configurações) grava todos de uma vez.
    _append_item_audit(session, dispatch, actor, ip_address, event_type="ITEM_DISPATCHED")
    session.commit()
    return DispatchResultItem(
        item_id=item.id, cnpj_normalized=item.cnpj_normalized, order_number=item.order_number,
        product=item.product, client_name=item.client_name, email_status=EmailDispatchStatus.SENT,
        writeback_status=WritebackStatus.PENDING, salesforce_message_id=dispatch.salesforce_message_id,
        recipient_email=dispatch.recipient_email,
    )


def _record_terminal_dispatch(
    session: Session,
    *,
    batch: DispatchBatchModel,
    item: OnboardingItemModel,
    env_mode: EnvironmentMode,
    request: BatchExecuteRequest,
    actor: UserModel,
    recipient: str,
    subject: str,
    body: str,
    target_status: str,
    email_status: EmailDispatchStatus,
    error_message: str,
    is_skipped: bool,
) -> DispatchResultItem:
    dispatch = DispatchModel(
        batch_id=batch.id,
        onboarding_item_id=item.id,
        cnpj_normalized=item.cnpj_normalized,
        order_number=item.order_number,
        product=item.product,
        client_name=item.client_name,
        environment_mode=env_mode.value,
        authorization_type=request.authorization_type.value,
        authorization_reason=request.reason,
        authorization_notes=request.notes,
        previous_status=item.spreadsheet_status,
        target_status=target_status,
        recipient_email=recipient,
        original_client_email=item.salesforce_contact_email,
        email_subject=subject,
        email_body_snapshot=body,
        email_status=email_status.value,
        writeback_status=WritebackStatus.NOT_APPLICABLE.value,
        last_error=error_message,
        triggered_by_user_id=actor.id,
    )
    session.add(dispatch)
    session.commit()
    return DispatchResultItem(
        item_id=item.id,
        cnpj_normalized=item.cnpj_normalized,
        order_number=item.order_number,
        product=item.product,
        client_name=item.client_name,
        email_status=email_status,
        writeback_status=WritebackStatus.NOT_APPLICABLE,
        recipient_email=recipient,
        error_message=None if is_skipped else error_message,
        skipped_reason=error_message if is_skipped else None,
    )


def _append_item_audit(
    session: Session,
    dispatch: DispatchModel,
    actor: UserModel,
    ip_address: str | None,
    *,
    event_type: str,
) -> None:
    audit_repository.append_audit_log(
        session,
        event_type=event_type,
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="dispatch",
        entity_id=str(dispatch.id),
        payload={
            "cnpj_normalized": dispatch.cnpj_normalized,
            "order_number": dispatch.order_number,
            "product": dispatch.product,
            "client_name": dispatch.client_name,
            "previous_status": dispatch.previous_status,
            "target_status": dispatch.target_status,
            "email_status": dispatch.email_status,
            "writeback_status": dispatch.writeback_status,
            "salesforce_message_id": dispatch.salesforce_message_id,
        },
    )
