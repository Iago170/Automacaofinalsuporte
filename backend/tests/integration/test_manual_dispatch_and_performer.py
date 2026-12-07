"""Tombamento de itens '- nddPay' como exceção e registro de quem tombou (TESTE x PRODUÇÃO)."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import Settings
from app.domain.enums import (
    AuthorizationType,
    EmailDispatchStatus,
    OperationalStatus,
    TriggerType,
    UserRole,
    WritebackStatus,
)
from app.domain.exceptions import DomainError
from app.domain.schemas import BatchExecuteRequest
from app.repositories import onboarding_repository, settings_repository, user_repository
from app.repositories.orm_models import AuditLogModel, OnboardingItemModel, UserModel
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import dispatch_service, spreadsheet_writeback_service, sync_service
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)

NDDPAY_CNPJ = "11111111000111"
EXCEPTION_REASON = "Emissão confirmada manualmente pelo suporte"


def _setup(
    session: Session, settings: Settings, *, environment_mode: str
) -> tuple[UserModel, OnboardingItemModel, FakeSpreadsheetProvider, FakeSalesforceProvider]:
    actor = user_repository.create_or_update_user(
        session, email="op@empresa.com.br", name="Operador Logado", role=UserRole.OPERADOR, active=True
    )
    settings_repository.get_or_create_settings(session).environment_mode = environment_mode
    session.commit()

    spreadsheets = FakeSpreadsheetProvider(
        build_synthetic_implantacao_xlsx([{
            "Pedido": "PED-1",
            "Cliente": "Cliente nddPay",
            "CNPJ": NDDPAY_CNPJ,
            "Status": "Pendente preencher KYC - nddPay",
            "Produto": "CIOT",
        }]),
        build_synthetic_volumetria_csv([
            (NDDPAY_CNPJ, "Cliente nddPay", "CIOT COM MF", "2026-11", "R$ 100,00", 5, "NDDCARGO"),
        ]),
    )
    crm = FakeSalesforceProvider(contacts={
        NDDPAY_CNPJ: SalesforceContactEvidence(encontrado_no_salesforce=True, contact_email="kyc@cliente.com.br"),
    })
    sync_service.run_synchronization(
        session,
        settings=settings,
        spreadsheets=spreadsheets,
        crm_contacts=crm,
        rule_engine=get_rule_engine(),
        trigger_type=TriggerType.MANUAL,
        actor_user=actor,
    )
    item = onboarding_repository.get_by_composite_key(
        session, cnpj_normalized=NDDPAY_CNPJ, order_number="PED-1", product="CIOT"
    )
    assert item is not None and item.operational_status == OperationalStatus.MANUAL_REQUIRED.value
    return actor, item, spreadsheets, crm


def _dispatch(session, actor, item, crm, **request_fields):
    return dispatch_service.execute_batch_dispatch(
        session,
        request=BatchExecuteRequest(
            item_ids=[item.id],
            authorization_type=AuthorizationType.OPERATOR_AUTHORIZED,
            reason=EXCEPTION_REASON,
            **request_fields,
        ),
        actor=actor,
        client_email_provider=crm,
        ip_address="127.0.0.1",
    )


def _batch_audit_payload(session: Session) -> dict:
    entry = session.scalar(select(AuditLogModel).where(AuditLogModel.event_type == "BATCH_EXECUTED"))
    assert entry is not None
    return entry.payload


def test_nddpay_item_is_dispatched_as_exception_and_updates_spreadsheet(
    db_session: Session, test_settings: Settings
) -> None:
    actor, item, spreadsheets, crm = _setup(db_session, test_settings, environment_mode="PRODUCTION")

    result = _dispatch(db_session, actor, item, crm)

    assert result.success_count == 1
    assert result.results[0].email_status == EmailDispatchStatus.SENT
    assert result.results[0].writeback_status == WritebackStatus.PENDING
    spreadsheet_writeback_service.run_pending_writebacks(
        db_session, spreadsheets=spreadsheets, trigger_type=TriggerType.SCHEDULED, app_timezone="America/Sao_Paulo"
    )
    assert len(spreadsheets.writebacks) == 1
    assert _batch_audit_payload(db_session)["authorization_reason"] == EXCEPTION_REASON


def test_nddpay_item_cannot_go_in_standard_batch(db_session: Session, test_settings: Settings) -> None:
    actor, item, spreadsheets, crm = _setup(db_session, test_settings, environment_mode="PRODUCTION")

    with pytest.raises(DomainError):
        dispatch_service.execute_batch_dispatch(
            db_session,
            request=BatchExecuteRequest(item_ids=[item.id], authorization_type=AuthorizationType.STANDARD),
            actor=actor,
            client_email_provider=crm,
            ip_address=None,
        )


def test_production_records_logged_user_and_ignores_typed_name(
    db_session: Session, test_settings: Settings
) -> None:
    actor, item, spreadsheets, crm = _setup(db_session, test_settings, environment_mode="PRODUCTION")

    _dispatch(db_session, actor, item, crm, performed_by_name="Nome Forjado")

    assert _batch_audit_payload(db_session)["performed_by"] == "Operador Logado"


def test_test_mode_requires_typed_name(db_session: Session, test_settings: Settings) -> None:
    actor, item, spreadsheets, crm = _setup(db_session, test_settings, environment_mode="TEST")

    with pytest.raises(DomainError, match="nome"):
        _dispatch(db_session, actor, item, crm, performed_by_name="   ")
    assert crm.sent_requests == []


def test_test_mode_records_typed_name_and_keeps_logged_actor(
    db_session: Session, test_settings: Settings
) -> None:
    actor, item, spreadsheets, crm = _setup(db_session, test_settings, environment_mode="TEST")

    _dispatch(db_session, actor, item, crm, performed_by_name="Maria Homologação")

    entry = db_session.scalar(select(AuditLogModel).where(AuditLogModel.event_type == "BATCH_EXECUTED"))
    assert entry.payload["performed_by"] == "Maria Homologação"
    assert entry.actor_user_id == actor.id
