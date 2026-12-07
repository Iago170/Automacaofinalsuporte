"""Serviço do registro de TMS e reavaliação imediata do filtro de exclusão."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.domain.enums import OperationalStatus, TmsIntegrationMode
from app.domain.schemas import TmsCreateOrUpdate, TmsRegistryRead
from app.repositories import (
    audit_repository,
    dispatch_repository,
    onboarding_repository,
    settings_repository,
    tms_repository,
)
from app.repositories.orm_models import OnboardingItemModel, TmsRegistryModel, UserModel
from app.rules.contract import (
    RuleEngine,
    RuleInput,
    RuleVerdict,
    SalesforceContactEvidence,
    VolumetriaEvidence,
    VolumetriaTipoResumo,
)


def list_tms_with_stats(session: Session) -> list[TmsRegistryRead]:
    entries = tms_repository.list_tms_entries(session)
    counts = tms_repository.count_items_by_tms(session)
    result: list[TmsRegistryRead] = []
    for entry in entries:
        total_cnt, handoff_cnt = counts.get(entry.name.strip().upper(), (0, 0))
        result.append(
            TmsRegistryRead(
                id=entry.id,
                name=entry.name,
                integration_mode=TmsIntegrationMode(entry.integration_mode),
                exclude_from_handoff=entry.exclude_from_handoff,
                external_id=entry.external_id,
                active=entry.active,
                notes=entry.notes,
                item_count=total_cnt,
                ready_before_filter_count=handoff_cnt,
            )
        )
    return result


def upsert_tms_entry(
    session: Session,
    *,
    payload: TmsCreateOrUpdate,
    actor: UserModel,
    ip_address: str | None,
) -> TmsRegistryModel:
    clean_name = payload.name.strip()
    existing = next(
        (e for e in tms_repository.list_tms_entries(session) if e.name.strip().upper() == clean_name.upper()),
        None,
    )
    if existing is None:
        existing = TmsRegistryModel(
            name=clean_name,
            integration_mode=payload.integration_mode.value,
            exclude_from_handoff=payload.exclude_from_handoff,
            active=payload.active,
            notes=payload.notes,
            updated_by_user_id=actor.id,
        )
        session.add(existing)
    else:
        existing.integration_mode = payload.integration_mode.value
        existing.exclude_from_handoff = payload.exclude_from_handoff
        existing.active = payload.active
        existing.notes = payload.notes
        existing.updated_by_user_id = actor.id

    audit_repository.append_audit_log(
        session,
        event_type="TMS_REGISTRY_UPDATED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="tms",
        entity_id=clean_name,
        payload=payload.model_dump(mode="json"),
    )
    session.commit()
    session.refresh(existing)
    return existing


def _reconstruct_volumetria(item: OnboardingItemModel) -> VolumetriaEvidence:
    ev = item.evidences or {}
    ops_raw = ev.get("operacoes_com_emissao") or []
    ops = [
        VolumetriaTipoResumo(
            tipo_operacao=str(o.get("tipo_operacao") or ""),
            total_qtd=int(o.get("total_qtd") or 0),
            total_valor=Decimal(str(o.get("total_valor") or "0")),
            meses_referencia=list(o.get("meses_referencia") or []),
        )
        for o in ops_raw
    ]
    return VolumetriaEvidence(
        cnpj_normalized=item.cnpj_normalized,
        encontrado_na_volumetria=bool(ev.get("encontrado_na_volumetria")),
        operacoes_com_emissao=ops,
        tipos_emitidos=set(ev.get("tipos_emitidos") or []),
    )


def update_excluded_tms_and_reevaluate(
    session: Session,
    *,
    excluded_names: list[str],
    rule_engine: RuleEngine,
    actor: UserModel,
    ip_address: str | None,
) -> list[str]:
    """Atualiza TMS excluídos (não tombar) e reavalia fila imediatamente no PostgreSQL."""
    updated_excluded = tms_repository.set_excluded_tms_names(
        session, excluded_names=excluded_names, actor_user_id=actor.id
    )
    settings_row = settings_repository.get_or_create_settings(session)
    rule_params: dict[str, Any] = dict(settings_row.rule_engine_params or {})
    rule_params["excluded_tms"] = updated_excluded

    prod_dispatched = dispatch_repository.get_production_dispatched_keys(session)
    now = datetime.now(timezone.utc)

    for item in onboarding_repository.list_all_items(session):
        already_dispatched = (
            item.cnpj_normalized,
            item.order_number,
            item.product,
        ) in prod_dispatched
        rule_input = RuleInput(
            cnpj_normalized=item.cnpj_normalized,
            order_number=item.order_number,
            product=item.product,
            client_name=item.client_name,
            spreadsheet_status=item.spreadsheet_status,
            partner_name=item.partner_name,
            tms_name=item.tms_name,
            responsible_name=item.responsible_name,
            volumetria=_reconstruct_volumetria(item),
            salesforce=SalesforceContactEvidence(
                encontrado_no_salesforce=bool(item.salesforce_account_id or item.salesforce_contact_email),
                account_id=item.salesforce_account_id,
                contact_name=item.salesforce_contact_name,
                contact_email=item.salesforce_contact_email,
            ),
            already_dispatched_in_prod=already_dispatched,
            rule_params=rule_params,
            evaluated_at=now,
        )
        output = rule_engine.evaluate(rule_input)
        op_status = (
            OperationalStatus.DISPATCHED
            if already_dispatched and output.verdict != RuleVerdict.FINALIZED
            else OperationalStatus(output.verdict.value)
        )
        if op_status == OperationalStatus.READY_FOR_HANDOFF and item.eligible_since is None:
            item.eligible_since = now
        elif op_status != OperationalStatus.READY_FOR_HANDOFF:
            item.eligible_since = None

        item.verdict = output.verdict.value
        item.operational_status = op_status.value
        item.applied_rule_code = output.rule_code
        item.verdict_reason = output.reason
        new_evidences = dict(item.evidences or {})
        new_evidences["is_tms_excluded"] = output.is_tms_excluded
        new_evidences["tms_excluded_filter_active"] = output.is_tms_excluded
        item.evidences = new_evidences

    audit_repository.append_audit_log(
        session,
        event_type="TMS_EXCLUSION_FILTER_UPDATED",
        actor_user_id=actor.id,
        actor_oid=actor.microsoft_oid,
        actor_name=actor.name,
        actor_email=actor.email,
        ip_address=ip_address,
        entity_type="tms_filter",
        payload={"excluded_tms": updated_excluded},
    )
    session.commit()
    return updated_excluded
