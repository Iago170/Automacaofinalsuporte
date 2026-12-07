"""Testes de integração para falha parcial no write-back e retentativa sem reenvio de e-mail."""

from app.domain.enums import (
    AuthorizationType,
    EmailDispatchStatus,
    TriggerType,
    UserRole,
    WritebackFailureState,
    WritebackStatus,
)
from app.domain.schemas import BatchExecuteRequest
from app.repositories import onboarding_repository, settings_repository, user_repository, writeback_repository
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import dispatch_service, spreadsheet_writeback_service, sync_service, writeback_service
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)


def test_partial_writeback_failure_creates_open_queue_and_retries_without_resending_email(
    db_session, test_settings
) -> None:
    actor = user_repository.create_or_update_user(
        db_session, email="op@empresa.com.br", name="Operador", role=UserRole.OPERADOR, active=True
    )
    settings_row = settings_repository.get_or_create_settings(db_session)
    settings_row.environment_mode = "PRODUCTION"
    db_session.commit()

    xlsx = build_synthetic_implantacao_xlsx([
        {
            "Pedido": "PED-99",
            "Cliente": "Cliente Lock Excel",
            "CNPJ": "33333333000133",
            "Status": "Pendente tombar para suporte",
            "Produto": "CIOT",
        }
    ])
    csv_bytes = build_synthetic_volumetria_csv([
        ("33333333000133", "Cliente Lock Excel", "CIOT COM MF", "2026-11", "R$ 900,00", 8, "NDDCARGO"),
    ])

    sp = FakeSpreadsheetProvider(xlsx, csv_bytes, fail_writeback_cnpjs={"33333333000133"})
    sf = FakeSalesforceProvider(
        contacts={
            "33333333000133": SalesforceContactEvidence(
                encontrado_no_salesforce=True, contact_email="lock@cliente.com.br"
            )
        }
    )

    sync_service.run_synchronization(
        db_session,
        settings=test_settings,
        spreadsheets=sp,
        crm_contacts=sf,
        rule_engine=get_rule_engine(),
        trigger_type=TriggerType.MANUAL,
        actor_user=actor,
    )
    item = onboarding_repository.get_by_composite_key(
        db_session, cnpj_normalized="33333333000133", order_number="PED-99", product="CIOT"
    )
    assert item is not None

    batch_resp = dispatch_service.execute_batch_dispatch(
        db_session,
        request=BatchExecuteRequest(item_ids=[item.id], authorization_type=AuthorizationType.STANDARD),
        actor=actor,
        client_email_provider=sf,
        ip_address="127.0.0.1",
    )
    # O envio não toca a planilha: e-mail enviado, gravação pendente para a rotina diária.
    assert batch_resp.success_count == 1
    assert batch_resp.results[0].email_status == EmailDispatchStatus.SENT
    assert batch_resp.results[0].writeback_status == WritebackStatus.PENDING
    assert len(sf.sent_requests) == 1

    # Rotina diária encontra a planilha bloqueada (423): o item vai para a fila de falhas.
    summary = spreadsheet_writeback_service.run_pending_writebacks(
        db_session, spreadsheets=sp, trigger_type=TriggerType.SCHEDULED, app_timezone="America/Sao_Paulo"
    )
    assert (summary.written, summary.failed) == (0, 1)
    assert "423" in (summary.error or "")

    open_failures = writeback_repository.list_failures(
        db_session, status=WritebackFailureState.OPEN.value
    )
    assert len(open_failures) == 1

    # Libera o lock simulado da planilha e executa retentativa manual
    sp.fail_writeback_cnpjs.clear()
    resolved = writeback_service.retry_failure_by_id(
        db_session,
        failure_id=open_failures[0].id,
        spreadsheets=sp,
        actor=actor,
        ip_address="127.0.0.1",
    )
    assert resolved.status == WritebackFailureState.RESOLVED.value
    assert resolved.attempts == 2
    assert len(sp.writebacks) == 1
    # Garantia crítica: e-mail NÃO foi reenviado na retentativa
    assert len(sf.sent_requests) == 1
