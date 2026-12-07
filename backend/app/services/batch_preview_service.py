"""Serviço de prévia de lotes e descarte/adiamento individual para datas futuras."""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.config.constants import STATUS_NDDPAY_MARKER, STATUS_PROTECTED_EXACT
from app.domain.enums import EnvironmentMode, OperationalStatus
from app.domain.exceptions import EmailValidationError, NotFoundError
from app.domain.schemas import BatchPreviewItem, BatchPreviewRequest, BatchPreviewResponse
from app.repositories import (
    audit_repository,
    dispatch_repository,
    onboarding_repository,
    settings_repository,
)
from app.repositories.orm_models import OnboardingItemModel, UserModel
from app.services.email_renderer import render_client_handoff_email


def is_protected_item(item: OnboardingItemModel) -> bool:
    """Hypercare/VIP: nunca enviados nem alterados, nem como exceção.

    "- nddPay" saiu desta lista por decisão do negócio: é tombado como exceção com motivo.
    """
    return item.spreadsheet_status.strip() in STATUS_PROTECTED_EXACT


def is_nddpay_item(item: OnboardingItemModel) -> bool:
    return STATUS_NDDPAY_MARKER in item.spreadsheet_status.strip().lower()


def defer_item_for_future_batch(
    session: Session,
    *,
    item_id: UUID,
    reason: str,
    target_date: date | None,
    actor: UserModel,
    ip_address: str | None,
) -> OnboardingItemModel:
    """Descarta/adia um item apenas do lote atual sem bloqueá-lo permanentemente."""
    item = onboarding_repository.get_item_by_id(session, item_id)
    if item is None:
        raise NotFoundError("Item de tombamento não encontrado.")

    defer_date = target_date or datetime.now(timezone.utc).date()
    item.deferred_for_date = defer_date
    item.deferred_by_user_id = actor.id
    item.deferred_reason = reason

    audit_repository.append_audit_log(
        session,
        event_type="ITEM_DEFERRED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="onboarding_item",
        entity_id=str(item.id),
        payload={
            "cnpj_normalized": item.cnpj_normalized,
            "order_number": item.order_number,
            "product": item.product,
            "client_name": item.client_name,
            "previous_status": item.spreadsheet_status,
            "deferred_for_date": str(defer_date),
            "reason": reason,
        },
    )
    session.commit()
    session.refresh(item)
    return item


def restore_deferred_item(
    session: Session,
    *,
    item_id: UUID,
    actor: UserModel,
    ip_address: str | None,
) -> OnboardingItemModel:
    """Reinsere imediatamente um item adiado na fila do dia."""
    item = onboarding_repository.get_item_by_id(session, item_id)
    if item is None:
        raise NotFoundError("Item de tombamento não encontrado.")

    item.deferred_for_date = None
    item.deferred_reason = None
    audit_repository.append_audit_log(
        session,
        event_type="ITEM_RESTORED_TO_QUEUE",
        actor_user_id=actor.id,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="onboarding_item",
        entity_id=str(item.id),
        payload={
            "cnpj_normalized": item.cnpj_normalized,
            "order_number": item.order_number,
            "product": item.product,
        },
    )
    session.commit()
    session.refresh(item)
    return item


def build_batch_preview(
    session: Session,
    *,
    request: BatchPreviewRequest,
    salesforce_mode: str,
) -> BatchPreviewResponse:
    """Gera resumo prévio do lote com destinatários, alertas e prévia HTML segura."""
    settings_row = settings_repository.get_or_create_settings(session)
    items = onboarding_repository.get_items_by_ids(session, request.item_ids)
    if len(items) != len(set(request.item_ids)):
        raise NotFoundError("Um ou mais itens selecionados não existem na base.")

    preview_items: list[BatchPreviewItem] = []
    valid_email_count = 0
    missing_email_count = 0
    exception_count = 0
    already_dispatched_count = 0

    for item in items:
        warnings: list[str] = []
        is_exception = item.operational_status != OperationalStatus.READY_FOR_HANDOFF.value
        if is_exception:
            exception_count += 1
            warnings.append(f"Item fora do critério padrão ({item.operational_status}) — exige autorização.")

        if is_protected_item(item):
            warnings.append("Status protegido (Hypercare / VIP) — não será enviado nem alterado.")
        elif is_nddpay_item(item):
            # Sem prometer escrita na planilha: no modo TESTE o write-back não acontece.
            warnings.append("Status '- nddPay' — tombamento manual como exceção (motivo obrigatório).")

        already_prod = dispatch_repository.has_production_dispatch(
            session,
            cnpj_normalized=item.cnpj_normalized,
            order_number=item.order_number,
            product=item.product,
        )
        if already_prod:
            already_dispatched_count += 1
            warnings.append("Já tombado anteriormente em PRODUÇÃO para este CNPJ + Pedido + Produto.")

        effective_recipient: str | None = None
        email_subject = ""
        email_html = ""
        try:
            rendered = render_client_handoff_email(item, settings_row)
            effective_recipient = rendered.effective_recipient
            email_subject = rendered.subject
            email_html = rendered.html_body
            valid_email_count += 1
        except EmailValidationError as exc:
            missing_email_count += 1
            warnings.append(str(exc))

        preview_items.append(
            BatchPreviewItem(
                item_id=item.id,
                cnpj_normalized=item.cnpj_normalized,
                order_number=item.order_number,
                product=item.product,
                client_name=item.client_name,
                tms_name=item.tms_name,
                spreadsheet_status=item.spreadsheet_status,
                operational_status=OperationalStatus(item.operational_status),
                effective_recipient=effective_recipient,
                original_client_email=item.salesforce_contact_email,
                email_subject=email_subject,
                email_html_preview=email_html,
                warnings=warnings,
                already_dispatched_in_prod=already_prod,
                is_exception_item=is_exception,
            )
        )

    return BatchPreviewResponse(
        environment_mode=EnvironmentMode(settings_row.environment_mode),
        salesforce_mode=salesforce_mode,
        total_selected=len(preview_items),
        valid_email_count=valid_email_count,
        missing_email_count=missing_email_count,
        exception_count=exception_count,
        already_dispatched_count=already_dispatched_count,
        items=preview_items,
    )
