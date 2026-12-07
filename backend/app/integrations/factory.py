"""Factory central de provedores externos baseada em Settings."""

from __future__ import annotations

from dataclasses import dataclass

from app.config.settings import Settings, get_settings
from app.integrations.graph_auth import GraphTokenProvider
from app.integrations.graph_mail import GraphMailClient
from app.integrations.graph_sharepoint import GraphSharePointClient
from app.integrations.local_spreadsheets import LocalSpreadsheetClient
from app.integrations.protocols import (
    ClientEmailProvider,
    CrmContactProvider,
    DailyReportMailProvider,
    SpreadsheetProvider,
)
from app.integrations.salesforce_auth import SalesforceTokenProvider
from app.integrations.salesforce_client import SalesforceClient
from app.integrations.salesforce_stub import SalesforceStubClient


@dataclass(slots=True)
class IntegrationBundle:
    spreadsheets: SpreadsheetProvider
    crm_contacts: CrmContactProvider
    client_email: ClientEmailProvider
    daily_mail: DailyReportMailProvider


def build_integrations(settings: Settings | None = None) -> IntegrationBundle:
    cfg = settings or get_settings()
    graph_tokens = GraphTokenProvider(cfg)

    spreadsheets: SpreadsheetProvider = (
        GraphSharePointClient(cfg, graph_tokens)
        if cfg.spreadsheet_source == "graph"
        else LocalSpreadsheetClient(cfg)
    )
    daily_mail = GraphMailClient(cfg, graph_tokens)

    if cfg.salesforce_mode == "live":
        sf_tokens = SalesforceTokenProvider(cfg)
        sf_client = SalesforceClient(cfg, sf_tokens)
        crm_contacts: CrmContactProvider = sf_client
        client_email: ClientEmailProvider = sf_client
    else:
        sf_stub = SalesforceStubClient(cfg)
        crm_contacts = sf_stub
        client_email = sf_stub

    return IntegrationBundle(
        spreadsheets=spreadsheets,
        crm_contacts=crm_contacts,
        client_email=client_email,
        daily_mail=daily_mail,
    )
