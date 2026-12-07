"""Rotas da fila operacional de tombamento, sincronização manual e descarte individual."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_integrations_dep, require_roles
from app.config.settings import Settings, get_settings
from app.domain.enums import TriggerType, UserRole
from app.domain.schemas import (
    DeferItemRequest,
    OnboardingItemRead,
    OnboardingListResponse,
    SyncRunRead,
)
from app.integrations.factory import IntegrationBundle
from app.repositories import onboarding_repository, tms_repository
from app.repositories.database import get_db_session
from app.rules.registry import get_rule_engine
from app.services import batch_preview_service, sync_service

router = APIRouter(prefix="/api/onboarding-items", tags=["Fila de Tombamento"])


@router.get("", response_model=OnboardingListResponse)
def list_onboarding_items(
    status_filter: str = Query(default="READY_FOR_HANDOFF"),
    search: str | None = Query(default=None),
    include_deferred_today: bool = Query(default=False),
    _auth: AuthContext = Depends(
        require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR, UserRole.VISUALIZADOR)
    ),
    db: Session = Depends(get_db_session),
) -> OnboardingListResponse:
    today = datetime.now(timezone.utc).date()
    items = onboarding_repository.list_items_filtered(
        db,
        status_filter=status_filter,
        search=search,
        today=today,
        include_deferred_today=include_deferred_today,
    )
    counts = onboarding_repository.get_summary_counts(db, today=today)
    excluded_tms = tms_repository.get_excluded_tms_names(db)
    return OnboardingListResponse(
        items=[OnboardingItemRead.model_validate(i) for i in items],
        counts=counts,
        excluded_tms=excluded_tms,
    )


@router.post("/sync", response_model=SyncRunRead)
def trigger_manual_sync(
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    integrations: IntegrationBundle = Depends(get_integrations_dep),
) -> SyncRunRead:
    run = sync_service.run_synchronization(
        db,
        settings=settings,
        spreadsheets=integrations.spreadsheets,
        crm_contacts=integrations.crm_contacts,
        rule_engine=get_rule_engine(),
        trigger_type=TriggerType.MANUAL,
        actor_user=auth.user,
        ip_address=auth.ip_address,
    )
    return SyncRunRead.model_validate(run)


@router.post("/{item_id}/defer", response_model=OnboardingItemRead)
def defer_onboarding_item(
    item_id: UUID,
    payload: DeferItemRequest,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
) -> OnboardingItemRead:
    item = batch_preview_service.defer_item_for_future_batch(
        db,
        item_id=item_id,
        reason=payload.reason,
        target_date=payload.target_date,
        actor=auth.user,
        ip_address=auth.ip_address,
    )
    return OnboardingItemRead.model_validate(item)


@router.post("/{item_id}/restore", response_model=OnboardingItemRead)
def restore_onboarding_item(
    item_id: UUID,
    auth: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.COORDENADOR, UserRole.OPERADOR)),
    db: Session = Depends(get_db_session),
) -> OnboardingItemRead:
    item = batch_preview_service.restore_deferred_item(
        db,
        item_id=item_id,
        actor=auth.user,
        ip_address=auth.ip_address,
    )
    return OnboardingItemRead.model_validate(item)
