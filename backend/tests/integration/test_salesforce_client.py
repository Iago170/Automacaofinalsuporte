"""Testes de integração do conector real pré-pronto do Salesforce (OAuth2 + SOQL + emailSimple)."""

import httpx
import respx

from app.config.settings import Settings
from app.integrations.protocols import EmailSendRequest
from app.integrations.salesforce_auth import SalesforceTokenProvider
from app.integrations.salesforce_client import SalesforceClient


@respx.mock
def test_salesforce_live_client_soql_and_email_simple() -> None:
    cfg = Settings(
        app_env="development",
        session_secret_key="chave-teste-muito-forte-com-mais-de-32-caracteres-1234",
        database_url="sqlite://",
        salesforce_mode="live",
        salesforce_auth_flow="client_credentials",
        salesforce_login_url="https://login.salesforce.com",
        salesforce_instance_url="https://exemplo.my.salesforce.com",
        salesforce_api_version="v61.0",
        salesforce_client_id="sf-client-id",
        salesforce_client_secret="sf-client-secret",
        salesforce_cnpj_field="CNPJ__c",
    )

    respx.post("https://login.salesforce.com/services/oauth2/token").mock(
        return_value=httpx.Response(
            200,
            json={
                "access_token": "sf-access-token-123",
                "instance_url": "https://exemplo.my.salesforce.com",
            },
        )
    )
    respx.get("https://exemplo.my.salesforce.com/services/data/v61.0/query").mock(
        return_value=httpx.Response(
            200,
            json={
                "records": [
                    {
                        "Id": "001ACC0001",
                        "Name": "Empresa Exemplo",
                        "CNPJ__c": "12.345.678/0001-90",
                        "Contacts": {
                            "records": [
                                {"Id": "003CON01", "Name": "Maria Silva", "Email": "maria@exemplo.com.br"}
                            ]
                        },
                    }
                ]
            },
        )
    )
    respx.post("https://exemplo.my.salesforce.com/services/data/v61.0/actions/standard/emailSimple").mock(
        return_value=httpx.Response(
            200,
            json=[{"isSuccess": True, "outputValues": {"messageId": "SF-LIVE-777"}}],
        )
    )

    client = SalesforceClient(cfg, SalesforceTokenProvider(cfg))
    contacts = client.fetch_contacts_by_cnpjs(["12345678000190"])
    assert "12345678000190" in contacts
    assert contacts["12345678000190"].contact_email == "maria@exemplo.com.br"

    send_res = client.send_handoff_email(
        EmailSendRequest(
            recipient_email="maria@exemplo.com.br",
            subject="Bem-vindo ao Suporte",
            html_body="<p>Teste</p>",
            cnpj_normalized="12345678000190",
            order_number="PED-1",
            product="CIOT",
        )
    )
    assert send_res.mode == "live"
    assert send_res.provider_message_id == "SF-LIVE-777"
