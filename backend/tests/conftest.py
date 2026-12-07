"""Fixtures compartilhadas e sintéticas (sem dados reais de clientes) para pytest."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date
from io import BytesIO

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config.settings import Settings
from app.integrations.excel_writeback import WRITEBACK_PROTECTED_ROW
from app.integrations.protocols import EmailSendRequest, EmailSendResult, WritebackOutcome
from app.repositories.orm_models import Base
from app.rules.contract import SalesforceContactEvidence


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        app_env="development",
        session_secret_key="chave-teste-muito-forte-com-mais-de-32-caracteres-1234",
        database_url="sqlite://",
        dev_local_auth_enabled=True,
        scheduler_enabled=False,
        salesforce_mode="stub",
        graph_mail_mode="log_only",
        spreadsheet_source="local",
        default_environment_mode="PRODUCTION",
    )


def build_synthetic_implantacao_xlsx(rows: list[dict[str, object]], list_oculto_tms: list[str] | None = None) -> bytes:
    """Cria Implantações.xlsx sintético com cabeçalho real na linha 7 (skiprows=6)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Controle Implantação"
    ws["B1"] = "Legendas"
    ws["C5"] = "Formulas"
    headers = [
        "Flag",
        "Pedido",
        "Cliente",
        "CNPJ",
        "Parceiro",
        "Status",
        "Data Pedido",
        "Produto",
        "TMS",
        "Executivo",
        " Treinamento",
        "Go live\nCIOT",
        "Go live\nVPO",
        "Data Tombamento",
        "Resposável",
        "Email",
    ]
    for col_idx, name in enumerate(headers, start=2):
        ws.cell(row=7, column=col_idx, value=name)

    for r_offset, item in enumerate(rows, start=8):
        ws.cell(row=r_offset, column=2, value=0)
        ws.cell(row=r_offset, column=3, value=item.get("Pedido"))
        ws.cell(row=r_offset, column=4, value=item.get("Cliente"))
        ws.cell(row=r_offset, column=5, value=item.get("CNPJ"))
        ws.cell(row=r_offset, column=6, value=item.get("Parceiro", "NDD"))
        ws.cell(row=r_offset, column=7, value=item.get("Status"))
        ws.cell(row=r_offset, column=8, value="2026-11-01")
        ws.cell(row=r_offset, column=9, value=item.get("Produto"))
        ws.cell(row=r_offset, column=10, value=item.get("TMS", "NDD"))
        ws.cell(row=r_offset, column=15, value=item.get("Data Tombamento"))
        ws.cell(row=r_offset, column=16, value=item.get("Resposável", "Operador X"))
        ws.cell(row=r_offset, column=17, value="ignorar@excel.com")

    if list_oculto_tms:
        lo = wb.create_sheet("list_oculto")
        lo.cell(row=2, column=17, value="TMS")
        for idx, name in enumerate(list_oculto_tms, start=3):
            lo.cell(row=idx, column=17, value=name)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_synthetic_volumetria_csv(rows: list[tuple[str, str, str, str, str, int, str]]) -> bytes:
    """Cria CSV UTF-16 TAB com separador de hífens e rodapé SQL."""
    lines = [
        "CNPJ\tContratante\tTipoOperacao\tMesReferencia\tValor\tQtd\tContractorType",
        "----\t-----------\t------------\t-------------\t-----\t---\t--------------",
    ]
    for cnpj, nome, tipo, mes, valor, qtd, ctype in rows:
        lines.append(f"{cnpj}\t{nome}\t{tipo}\t{mes}\t{valor}\t{qtd}\t{ctype}")
    lines.append("")
    lines.append(f"({len(rows)} rows affected)")
    return "\n".join(lines).encode("utf-16")


class FakeSpreadsheetProvider:
    def __init__(self, imp_bytes: bytes, vol_bytes: bytes, *, fail_writeback_cnpjs: set[str] | None = None) -> None:
        self.imp_bytes = imp_bytes
        self.vol_bytes = vol_bytes
        self.fail_writeback_cnpjs = fail_writeback_cnpjs or set()
        self.missing_row_cnpjs: set[str] = set()
        self.protected_row_cnpjs: set[str] = set()
        self.writebacks: list[tuple[str, str, str, str]] = []
        self.batch_runs = 0

    def download_implantacao_bytes(self) -> bytes:
        return self.imp_bytes

    def download_volumetria_bytes(self) -> bytes:
        return self.vol_bytes

    def writeback_handoff_status(
        self,
        *,
        cnpj_normalized: str,
        order_number: str,
        product: str,
        target_status: str,
        fill_handoff_date: bool,
        handoff_date: date,
    ) -> WritebackOutcome:
        if cnpj_normalized in self.fail_writeback_cnpjs:
            from app.domain.exceptions import IntegrationError

            raise IntegrationError("HTTP 423 Locked na planilha", http_status=423, service="sharepoint")
        self.writebacks.append((cnpj_normalized, order_number, product, target_status))
        return WritebackOutcome(updated_rows=1, location_detail="fake://sheet")

    def writeback_handoff_statuses(self, entries, *, fill_handoff_date: bool) -> list[int]:
        """Simula a gravação diária: um CNPJ em fail_writeback_cnpjs trava o arquivo inteiro (423)."""
        self.batch_runs += 1
        if any(e.cnpj_normalized in self.fail_writeback_cnpjs for e in entries):
            from app.domain.exceptions import IntegrationError

            raise IntegrationError("HTTP 423 Locked na planilha", http_status=423, service="sharepoint")
        updated = []
        for e in entries:
            if e.cnpj_normalized in self.missing_row_cnpjs:
                updated.append(0)
                continue
            if e.cnpj_normalized in self.protected_row_cnpjs:
                updated.append(WRITEBACK_PROTECTED_ROW)
                continue
            self.writebacks.append((e.cnpj_normalized, e.order_number, e.product, e.target_status))
            updated.append(1)
        return updated

    def health_check(self) -> tuple[str, str]:
        return "OK", "Fake"


class FakeSalesforceProvider:
    def __init__(
        self,
        contacts: dict[str, SalesforceContactEvidence] | None = None,
        *,
        fail_send_cnpjs: set[str] | None = None,
    ) -> None:
        self.contacts = contacts or {}
        self.fail_send_cnpjs = fail_send_cnpjs or set()
        self.sent_requests: list[EmailSendRequest] = []

    @property
    def mode_name(self) -> str:
        return "stub"

    def fetch_contacts_by_cnpjs(self, cnpjs: list[str]) -> dict[str, SalesforceContactEvidence]:
        return {c: self.contacts[c] for c in cnpjs if c in self.contacts}

    def send_handoff_email(self, request: EmailSendRequest) -> EmailSendResult:
        if request.cnpj_normalized in self.fail_send_cnpjs:
            from app.domain.exceptions import IntegrationError

            raise IntegrationError("Falha simulada Salesforce", http_status=500, service="salesforce")
        self.sent_requests.append(request)
        return EmailSendResult(provider_message_id=f"SF-MSG-{len(self.sent_requests)}", mode="stub")

    def health_check(self) -> tuple[str, str]:
        return "OK", "Fake"
