"""Serviço de sincronização agendada/manual com advisory lock (sem disparo automático)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.config.constants import SYNC_ADVISORY_LOCK_KEY
from app.config.logging import get_logger
from app.config.settings import Settings
from app.domain.enums import OperationalStatus, SyncStatus, TriggerType
from app.domain.exceptions import ConflictError
from app.integrations.protocols import CrmContactProvider, SpreadsheetProvider
from app.parsers.implantacao_parser import ImplantacaoParseResult, ImplantacaoRow, parse_implantacao_excel
from app.parsers.volumetria_parser import parse_volumetria_csv
from app.repositories import (
    audit_repository,
    dispatch_repository,
    onboarding_repository,
    settings_repository,
    sync_repository,
    tms_repository,
)
from app.repositories.database import advisory_lock
from app.repositories.orm_models import OnboardingItemModel, SyncRunModel, UserModel
from app.rules.contract import (
    RuleEngine,
    RuleInput,
    RuleOutput,
    RuleVerdict,
    SalesforceContactEvidence,
    VolumetriaEvidence,
)

_logger = get_logger(__name__)


def _resolve_operational_status(
    output: RuleOutput, *, already_dispatched_in_prod: bool
) -> OperationalStatus:
    if already_dispatched_in_prod and output.verdict != RuleVerdict.FINALIZED:
        return OperationalStatus.DISPATCHED
    return OperationalStatus(output.verdict.value)


def _upsert_onboarding_item(
    session: Session,
    *,
    row: ImplantacaoRow,
    sf_evidence: SalesforceContactEvidence,
    output: RuleOutput,
    already_dispatched: bool,
    sync_run_id: UUID,
    now: datetime,
) -> OperationalStatus:
    existing = onboarding_repository.get_by_composite_key(
        session,
        cnpj_normalized=row.cnpj_normalized,
        order_number=row.order_number,
        product=row.product,
    )
    op_status = _resolve_operational_status(output, already_dispatched_in_prod=already_dispatched)

    evidences_payload = dict(output.evidences)
    evidences_payload["required_operations"] = output.required_operations
    evidences_payload["confirmed_operations"] = output.confirmed_operations
    evidences_payload["missing_operations"] = output.missing_operations
    evidences_payload["is_tms_excluded"] = output.is_tms_excluded
    evidences_payload["sheet_row_numbers"] = row.row_numbers
    if len(row.row_numbers) > 1:
        evidences_payload["duplicate_rows_in_sheet"] = len(row.row_numbers)

    if existing is None:
        eligible_since = now if op_status == OperationalStatus.READY_FOR_HANDOFF else None
        model = OnboardingItemModel(
            cnpj_normalized=row.cnpj_normalized,
            order_number=row.order_number,
            product=row.product,
            client_name=row.client_name,
            partner_name=row.partner_name,
            tms_name=row.tms_name,
            responsible_name=row.responsible_name,
            spreadsheet_status=row.spreadsheet_status,
            salesforce_account_id=sf_evidence.account_id,
            salesforce_contact_name=sf_evidence.contact_name,
            salesforce_contact_email=sf_evidence.contact_email,
            verdict=output.verdict.value,
            operational_status=op_status.value,
            applied_rule_code=output.rule_code,
            verdict_reason=output.reason,
            evidences=evidences_payload,
            eligible_since=eligible_since,
            last_sync_run_id=sync_run_id,
            last_synced_at=now,
        )
        session.add(model)
        return op_status

    # Preserva eligible_since desde a primeira vez em que ficou pronto para tombamento
    if op_status == OperationalStatus.READY_FOR_HANDOFF and existing.eligible_since is None:
        existing.eligible_since = now
    elif op_status != OperationalStatus.READY_FOR_HANDOFF:
        existing.eligible_since = None

    existing.client_name = row.client_name
    existing.partner_name = row.partner_name
    existing.tms_name = row.tms_name
    existing.responsible_name = row.responsible_name
    existing.spreadsheet_status = row.spreadsheet_status
    existing.salesforce_account_id = sf_evidence.account_id
    existing.salesforce_contact_name = sf_evidence.contact_name
    existing.salesforce_contact_email = sf_evidence.contact_email
    existing.verdict = output.verdict.value
    existing.operational_status = op_status.value
    existing.applied_rule_code = output.rule_code
    existing.verdict_reason = output.reason
    existing.evidences = evidences_payload
    existing.last_sync_run_id = sync_run_id
    existing.last_synced_at = now
    return op_status


def run_synchronization(
    session: Session,
    *,
    settings: Settings,
    spreadsheets: SpreadsheetProvider,
    crm_contacts: CrmContactProvider,
    rule_engine: RuleEngine,
    trigger_type: TriggerType,
    actor_user: UserModel | None = None,
    ip_address: str | None = None,
) -> SyncRunModel:
    """Executa carga, cruzamento, motor de regras e montagem de filas sem enviar e-mails."""
    with advisory_lock(session, SYNC_ADVISORY_LOCK_KEY) as acquired:
        if not acquired:
            raise ConflictError("Já existe uma sincronização em andamento.")

        run = sync_repository.create_sync_run(
            session,
            trigger_type=trigger_type,
            triggered_by_user_id=actor_user.id if actor_user else None,
        )
        session.commit()

        try:
            imp_bytes = spreadsheets.download_implantacao_bytes()
            vol_bytes = spreadsheets.download_volumetria_bytes()

            imp_parsed: ImplantacaoParseResult = parse_implantacao_excel(
                imp_bytes, sheet_name=settings.graph_implantacao_sheet_name
            )
            vol_parsed = parse_volumetria_csv(vol_bytes)

            discovered_tms = list(imp_parsed.catalog_tms_names)
            for row in imp_parsed.items:
                if row.tms_name:
                    discovered_tms.append(row.tms_name)
            tms_repository.ensure_tms_names_registered(session, discovered_tms)
            excluded_tms = tms_repository.get_excluded_tms_names(session)

            settings_row = settings_repository.get_or_create_settings(session)
            rule_params: dict[str, Any] = dict(settings_row.rule_engine_params or {})
            rule_params["excluded_tms"] = excluded_tms

            cnpjs = sorted({row.cnpj_normalized for row in imp_parsed.items})
            sf_map = crm_contacts.fetch_contacts_by_cnpjs(cnpjs)
            prod_dispatched_keys = dispatch_repository.get_production_dispatched_keys(session)

            now = datetime.now(timezone.utc)
            counters = {
                OperationalStatus.READY_FOR_HANDOFF: 0,
                OperationalStatus.STANDBY: 0,
                OperationalStatus.MANUAL_REQUIRED: 0,
                OperationalStatus.BLOCKED: 0,
                OperationalStatus.SKIPPED: 0,
            }

            for row in imp_parsed.items:
                vol_evidence = vol_parsed.by_cnpj.get(
                    row.cnpj_normalized,
                    VolumetriaEvidence(cnpj_normalized=row.cnpj_normalized, encontrado_na_volumetria=False),
                )
                sf_evidence = sf_map.get(
                    row.cnpj_normalized,
                    SalesforceContactEvidence(encontrado_no_salesforce=False),
                )
                already_dispatched = (
                    row.cnpj_normalized,
                    row.order_number,
                    row.product,
                ) in prod_dispatched_keys

                rule_input = RuleInput(
                    cnpj_normalized=row.cnpj_normalized,
                    order_number=row.order_number,
                    product=row.product,
                    client_name=row.client_name,
                    spreadsheet_status=row.spreadsheet_status,
                    partner_name=row.partner_name,
                    tms_name=row.tms_name,
                    responsible_name=row.responsible_name,
                    volumetria=vol_evidence,
                    salesforce=sf_evidence,
                    already_dispatched_in_prod=already_dispatched,
                    rule_params=rule_params,
                    evaluated_at=now,
                )
                output = rule_engine.evaluate(rule_input)
                op_status = _upsert_onboarding_item(
                    session,
                    row=row,
                    sf_evidence=sf_evidence,
                    output=output,
                    already_dispatched=already_dispatched,
                    sync_run_id=run.id,
                    now=now,
                )
                if op_status in counters:
                    counters[op_status] += 1

            metadata = {
                "sheet_name": imp_parsed.sheet_name,
                "header_row_detected": imp_parsed.header_row_detected,
                "rows_without_cnpj": imp_parsed.rows_without_cnpj,
                "rows_without_order": imp_parsed.rows_without_order,
                "duplicate_key_count": imp_parsed.duplicate_key_count,
                "volumetria_skipped_rows": vol_parsed.skipped_rows,
                "volumetria_encoding": vol_parsed.encoding_detected,
                "salesforce_mode": crm_contacts.mode_name,
                "excluded_tms_count": len(excluded_tms),
                "rule_engine": rule_engine.engine_name,
            }

            sync_repository.finish_sync_run(
                session,
                run,
                status=SyncStatus.SUCCESS,
                total_implantacao_rows=imp_parsed.total_raw_rows,
                total_volumetria_rows=vol_parsed.valid_rows,
                ready_count=counters[OperationalStatus.READY_FOR_HANDOFF],
                standby_count=counters[OperationalStatus.STANDBY],
                manual_required_count=counters[OperationalStatus.MANUAL_REQUIRED],
                blocked_count=counters[OperationalStatus.BLOCKED],
                skipped_count=counters[OperationalStatus.SKIPPED],
                source_metadata=metadata,
            )
            audit_repository.append_audit_log(
                session,
                event_type="SYNC_COMPLETED",
                actor_user_id=actor_user.id if actor_user else None,
                actor_oid=actor_user.microsoft_oid if actor_user else None,
                actor_name=actor_user.name if actor_user else "Agendador",
                actor_email=actor_user.email if actor_user else None,
                ip_address=ip_address,
                entity_type="sync_run",
                entity_id=str(run.id),
                payload={
                    "trigger_type": trigger_type.value,
                    "ready_count": counters[OperationalStatus.READY_FOR_HANDOFF],
                    "blocked_count": counters[OperationalStatus.BLOCKED],
                },
            )
            session.commit()
            return run
        except Exception as exc:
            _logger.exception("sync_run_failed", sync_run_id=str(run.id), error=str(exc))
            session.rollback()
            run = session.get(SyncRunModel, run.id) or run
            sync_repository.finish_sync_run(
                session,
                run,
                status=SyncStatus.FAILED,
                error_message=str(exc),
            )
            audit_repository.append_audit_log(
                session,
                event_type="SYNC_FAILED",
                actor_user_id=actor_user.id if actor_user else None,
                actor_email=actor_user.email if actor_user else None,
                entity_type="sync_run",
                entity_id=str(run.id),
                payload={"error": str(exc)},
            )
            session.commit()
            raise
