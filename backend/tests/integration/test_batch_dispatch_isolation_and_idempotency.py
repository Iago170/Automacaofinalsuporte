"""Testes de integração de execução de lote: isolamento de erros, idempotência e descarte."""

from datetime import date

from app.domain.enums import AuthorizationType, OperationalStatus, TriggerType, UserRole
from app.domain.schemas import BatchExecuteRequest
from app.repositories import onboarding_repository, settings_repository, user_repository
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import batch_preview_service, dispatch_service, spreadsheet_writeback_service, sync_service
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)


def test_batch_isolates_failures_enforces_idempotency_and_allows_different_product(
    db_session, test_settings
) -> None:
    actor = user_repository.create_or_update_user(
        db_session, email="op@empresa.com.br", name="Operador", role=UserRole.OPERADOR, active=True
    )
    settings_row = settings_repository.get_or_create_settings(db_session)
    settings_row.environment_mode = "PRODUCTION"
    db_session.commit()

    # Mesmo CNPJ 11111111000111 com dois produtos/pedidos distintos + CNPJ 22222222000122 que falha no SF
    xlsx = build_synthetic_implantacao_xlsx([
        {
            "Pedido": "PED-1",
            "Cliente": "Cliente Multi",
            "CNPJ": "11111111000111",
            "Status": "Pendente tombar para suporte",
            "Produto": "CIOT",
        },
        {
            "Pedido": "PED-2",
            "Cliente": "Cliente Multi",
            "CNPJ": "11111111000111",
            "Status": "Pendente tombar para suporte",
            "Produto": "VPO",
        },
        {
            "Pedido": "PED-3",
            "Cliente": "Cliente Falha SF",
            "CNPJ": "22222222000122",
            "Status": "Pendente tombar para suporte",
            "Produto": "CIOT",
        },
    ])
    csv_bytes = build_synthetic_volumetria_csv([
        ("11111111000111", "Cliente Multi", "CIOT COM MF", "2026-11", "R$ 100,00", 5, "NDDCARGO"),
        ("11111111000111", "Cliente Multi", "Pedágio", "2026-11", "R$ 80,00", 4, "NDDCARGO"),
        ("22222222000122", "Cliente Falha SF", "CIOT COM MF", "2026-11", "R$ 200,00", 2, "NDDCARGO"),
    ])

    sp = FakeSpreadsheetProvider(xlsx, csv_bytes)
    sf = FakeSalesforceProvider(
        contacts={
            "11111111000111": SalesforceContactEvidence(
                encontrado_no_salesforce=True, contact_email="multi@cliente.com.br"
            ),
            "22222222000122": SalesforceContactEvidence(
                encontrado_no_salesforce=True, contact_email="falha@cliente.com.br"
            ),
        },
        fail_send_cnpjs={"22222222000122"},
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

    item_ciot = onboarding_repository.get_by_composite_key(
        db_session, cnpj_normalized="11111111000111", order_number="PED-1", product="CIOT"
    )
    item_vpo = onboarding_repository.get_by_composite_key(
        db_session, cnpj_normalized="11111111000111", order_number="PED-2", product="VPO"
    )
    item_fail = onboarding_repository.get_by_composite_key(
        db_session, cnpj_normalized="22222222000122", order_number="PED-3", product="CIOT"
    )
    assert item_ciot and item_vpo and item_fail

    # Lote 1: inclui PED-1 (sucesso) e PED-3 (falha no SF — não interrompe PED-1)
    resp1 = dispatch_service.execute_batch_dispatch(
        db_session,
        request=BatchExecuteRequest(
            item_ids=[item_ciot.id, item_fail.id],
            authorization_type=AuthorizationType.STANDARD,
        ),
        actor=actor,
        client_email_provider=sf,
        ip_address="127.0.0.1",
    )
    assert resp1.success_count == 1
    assert resp1.error_count == 1

    # Lote 2: tenta reenviar PED-1 (bloqueado por idempotência) e envia PED-2 (mesmo CNPJ, outro Pedido/Produto -> permitido!)
    resp2 = dispatch_service.execute_batch_dispatch(
        db_session,
        request=BatchExecuteRequest(
            item_ids=[item_ciot.id, item_vpo.id],
            authorization_type=AuthorizationType.COORDINATOR_AUTHORIZED,
            reason="Autorizado pelo coordenador",
        ),
        actor=actor,
        client_email_provider=sf,
        ip_address="127.0.0.1",
    )
    assert resp2.skipped_idempotent == 1
    assert resp2.success_count == 1
    assert len(sf.sent_requests) == 2
    # Envio não grava na planilha: os 2 itens ficam pendentes para a rotina diária.
    assert sp.writebacks == []
    summary = spreadsheet_writeback_service.run_pending_writebacks(
        db_session, spreadsheets=sp, trigger_type=TriggerType.SCHEDULED, app_timezone="America/Sao_Paulo"
    )
    assert (summary.pending, summary.written, summary.failed) == (2, 2, 0)
    assert sp.batch_runs == 1  # um download/upload para todos os itens
    assert len(sp.writebacks) == 2

    # Descarte para lote futuro: não bloqueia nem muda status para erro; permanece elegível amanhã
    today = date(2026, 12, 1)
    tomorrow = date(2026, 12, 2)
    batch_preview_service.defer_item_for_future_batch(
        db_session,
        item_id=item_fail.id,
        reason="Aguardar confirmação do cliente amanhã",
        target_date=today,
        actor=actor,
        ip_address="127.0.0.1",
    )
    visible_today = onboarding_repository.list_items_filtered(
        db_session, status_filter=OperationalStatus.READY_FOR_HANDOFF.value, today=today
    )
    visible_tomorrow = onboarding_repository.list_items_filtered(
        db_session, status_filter=OperationalStatus.READY_FOR_HANDOFF.value, today=tomorrow
    )
    assert all(i.id != item_fail.id for i in visible_today)
    assert any(i.id == item_fail.id for i in visible_tomorrow)
