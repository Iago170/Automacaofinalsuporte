"""Testes de integração da sincronização, carga de TMS e preservação de eligible_since."""

from app.domain.enums import OperationalStatus, TriggerType, UserRole
from app.repositories import onboarding_repository, settings_repository, tms_repository, user_repository
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import sync_service, tms_service
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)


def test_sync_populates_queue_and_tms_exclusion_reevaluates(db_session, test_settings) -> None:
    actor = user_repository.create_or_update_user(
        db_session, email="coord@empresa.com.br", name="Coordenador", role=UserRole.COORDENADOR, active=True
    )
    settings_repository.get_or_create_settings(db_session)
    db_session.commit()

    xlsx = build_synthetic_implantacao_xlsx(
        [
            {
                "Pedido": "PED-10",
                "Cliente": "Trans NDD",
                "CNPJ": "11111111000111",
                "Status": "Pendente tombar para suporte",
                "Produto": "CIOT",
                "TMS": "NDD",
            },
            {
                "Pedido": "PED-11",
                "Cliente": "Trans SSW",
                "CNPJ": "22222222000122",
                "Status": "Pendente 1ª Emissão",
                "Produto": "VPO",
                "TMS": "SSW",
            },
        ],
        list_oculto_tms=["NDD", "SSW"],
    )
    csv_bytes = build_synthetic_volumetria_csv([
        ("11111111000111", "Trans NDD", "CIOT COM MF", "2026-11", "R$ 100,00", 3, "NDDCARGO"),
        ("22222222000122", "Trans SSW", "Pedágio", "2026-11", "R$ 50,00", 2, "NDDCARGO"),
    ])

    sp = FakeSpreadsheetProvider(xlsx, csv_bytes)
    sf = FakeSalesforceProvider(
        contacts={
            "11111111000111": SalesforceContactEvidence(
                encontrado_no_salesforce=True, contact_email="ndd@cliente.com.br"
            ),
            "22222222000122": SalesforceContactEvidence(
                encontrado_no_salesforce=True, contact_email="ssw@cliente.com.br"
            ),
        }
    )
    engine = get_rule_engine()

    run = sync_service.run_synchronization(
        db_session,
        settings=test_settings,
        spreadsheets=sp,
        crm_contacts=sf,
        rule_engine=engine,
        trigger_type=TriggerType.MANUAL,
        actor_user=actor,
    )
    # Nenhuma regra dispara e-mails em segundo plano durante o sync
    assert sf.sent_requests == []
    assert run.ready_count == 2

    # Marca SSW para NÃO ser tombado via filtro de exclusão de TMS
    tms_service.update_excluded_tms_and_reevaluate(
        db_session,
        excluded_names=["SSW"],
        rule_engine=engine,
        actor=actor,
        ip_address="127.0.0.1",
    )

    ssw_item = onboarding_repository.get_by_composite_key(
        db_session, cnpj_normalized="22222222000122", order_number="PED-11", product="VPO"
    )
    ndd_item = onboarding_repository.get_by_composite_key(
        db_session, cnpj_normalized="11111111000111", order_number="PED-10", product="CIOT"
    )
    assert ssw_item is not None and ssw_item.operational_status == OperationalStatus.BLOCKED.value
    assert ssw_item.applied_rule_code == "EXCLUDED_BY_TMS_FILTER"
    assert ndd_item is not None and ndd_item.operational_status == OperationalStatus.READY_FOR_HANDOFF.value
    assert tms_repository.get_excluded_tms_names(db_session) == ["SSW"]
