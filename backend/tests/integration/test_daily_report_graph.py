"""Testes de integração do Relatório Diário via Microsoft Graph Mail (respx) e CSV."""

import json

import httpx
import respx

from app.config.settings import Settings
from app.domain.enums import AuthorizationType, EmailDispatchStatus, TriggerType, UserRole
from app.domain.schemas import BatchExecuteRequest
from app.integrations.graph_auth import GraphTokenProvider
from app.integrations.graph_mail import GraphMailClient
from app.repositories import onboarding_repository, settings_repository, user_repository
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import dispatch_service, report_service, sync_service
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)


@respx.mock
def test_daily_report_sends_html_to_coordinator_via_graph_mail(db_session) -> None:
    cfg = Settings(
        app_env="development",
        session_secret_key="chave-teste-muito-forte-com-mais-de-32-caracteres-1234",
        database_url="sqlite://",
        graph_tenant_id="11111111-1111-1111-1111-111111111111",
        graph_client_id="22222222-2222-2222-2222-222222222222",
        graph_client_secret="graph-secret",
        graph_mail_sender_upn="automacao@empresa.com.br",
        graph_mail_mode="live",
        default_coordinator_email="coord.suporte@empresa.com.br",
        default_environment_mode="PRODUCTION",
    )

    respx.post("https://login.microsoftonline.com/11111111-1111-1111-1111-111111111111/oauth2/v2.0/token").mock(
        return_value=httpx.Response(200, json={"access_token": "graph-token-xyz", "expires_in": 3600})
    )
    mail_route = respx.post("https://graph.microsoft.com/v1.0/users/automacao@empresa.com.br/sendMail").mock(
        return_value=httpx.Response(202, headers={"request-id": "GRAPH-REQ-999"})
    )

    actor = user_repository.create_or_update_user(
        db_session, email="op@empresa.com.br", name="Operador", role=UserRole.OPERADOR, active=True
    )
    settings_row = settings_repository.get_or_create_settings(db_session)
    settings_row.coordinator_email = "coord.suporte@empresa.com.br"
    settings_row.coordinator_cc_emails = ["lider@empresa.com.br"]
    settings_row.environment_mode = "PRODUCTION"
    db_session.commit()

    xlsx = build_synthetic_implantacao_xlsx([
        {
            "Pedido": "PED-500",
            "Cliente": "Cliente Relatório",
            "CNPJ": "44444444000144",
            "Status": "Pendente tombar para suporte",
            "Produto": "CIOT",
        }
    ])
    csv_bytes = build_synthetic_volumetria_csv([
        ("44444444000144", "Cliente Relatório", "CIOT COM MF", "2026-11", "R$ 300,00", 5, "NDDCARGO"),
    ])
    sp = FakeSpreadsheetProvider(xlsx, csv_bytes)
    sf = FakeSalesforceProvider(
        contacts={
            "44444444000144": SalesforceContactEvidence(
                encontrado_no_salesforce=True, contact_email="rel@cliente.com.br"
            )
        }
    )

    sync_service.run_synchronization(
        db_session,
        settings=cfg,
        spreadsheets=sp,
        crm_contacts=sf,
        rule_engine=get_rule_engine(),
        trigger_type=TriggerType.MANUAL,
        actor_user=actor,
    )
    item = onboarding_repository.get_by_composite_key(
        db_session, cnpj_normalized="44444444000144", order_number="PED-500", product="CIOT"
    )
    assert item is not None

    dispatch_service.execute_batch_dispatch(
        db_session,
        request=BatchExecuteRequest(item_ids=[item.id], authorization_type=AuthorizationType.STANDARD),
        actor=actor,
        client_email_provider=sf,
        ip_address="127.0.0.1",
    )

    graph_mail = GraphMailClient(cfg, GraphTokenProvider(cfg))
    report = report_service.generate_and_send_daily_report(
        db_session,
        daily_mail=graph_mail,
        trigger_type=TriggerType.SCHEDULED,
    )

    assert report.delivery_status == EmailDispatchStatus.SENT.value
    assert report.graph_message_id == "GRAPH-REQ-999"
    assert mail_route.called
    sent_payload = json.loads(mail_route.calls.last.request.content.decode("utf-8"))
    assert sent_payload["message"]["toRecipients"][0]["emailAddress"]["address"] == "coord.suporte@empresa.com.br"
    assert "Cliente Relatório" in sent_payload["message"]["body"]["content"]

    csv_export = report_service.export_dispatches_csv(db_session)
    assert "PED-500" in csv_export
    assert "44.444.444/0001-44" in csv_export
