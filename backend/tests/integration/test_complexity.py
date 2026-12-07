"""Complexidade (Big O) dos caminhos que crescem com o volume.

Mede operações, não tempo: consultas ao banco, chamadas ao Salesforce e linhas da planilha
lidas. Contagem é determinística; tempo varia com a máquina e deixaria a suíte instável.
Para cada caminho, roda o mesmo cenário com tamanhos diferentes e confere o crescimento.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from io import BytesIO
from itertools import pairwise

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config.settings import Settings
from app.domain.enums import TriggerType, UserRole
from app.domain.schemas import BatchPreviewRequest
from app.integrations import excel_writeback
from app.integrations.protocols import WritebackEntry
from app.repositories import onboarding_repository, settings_repository, user_repository
from app.repositories.orm_models import Base
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import sync_service
from app.services.batch_preview_service import build_batch_preview
from app.services.email_template_security import sanitize_body_template
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)


class _CountingSalesforce(FakeSalesforceProvider):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.fetch_calls = 0

    def fetch_contacts_by_cnpjs(self, cnpjs):
        self.fetch_calls += 1
        return super().fetch_contacts_by_cnpjs(cnpjs)


@contextmanager
def _fresh_session() -> Iterator[tuple[Session, Engine]]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool, future=True
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    try:
        yield session, engine
    finally:
        session.close()
        engine.dispose()


@contextmanager
def _count_queries(engine: Engine) -> Iterator[list[int]]:
    counter = [0]

    def _on_execute(*_args, **_kwargs) -> None:
        counter[0] += 1

    event.listen(engine, "before_cursor_execute", _on_execute)
    try:
        yield counter
    finally:
        event.remove(engine, "before_cursor_execute", _on_execute)


@contextmanager
def _count_database_work(engine: Engine) -> Iterator[list[int]]:
    """Instruções executadas pelo SQLite (a cada 100): acompanha as linhas que o banco percorre.

    Contar consultas não basta: uma consulta que lê a fila inteira a cada linha mantém o número
    de consultas linear, mas o trabalho do banco vira O(N²).
    """
    counter = [0]

    def _tick() -> int:
        counter[0] += 1
        return 0

    raw = engine.raw_connection()
    raw.driver_connection.set_progress_handler(_tick, 100)
    try:
        yield counter
    finally:
        raw.driver_connection.set_progress_handler(None, 0)
        raw.close()


def _cnpj(i: int) -> str:
    return f"{i:08d}000{i % 100:03d}"[:14].ljust(14, "0")


def _sync(session: Session, settings: Settings, n: int) -> _CountingSalesforce:
    rows = [
        {"Pedido": f"PED-{i}", "Cliente": f"Cliente {i}", "CNPJ": _cnpj(i),
         "Status": "Pendente tombar para suporte", "Produto": "CIOT"}
        for i in range(1, n + 1)
    ]
    volumetria = [
        (_cnpj(i), f"Cliente {i}", "CIOT COM MF", "2026-11", "R$ 100,00", 5, "NDDCARGO")
        for i in range(1, n + 1)
    ]
    sf = _CountingSalesforce(contacts={
        _cnpj(i): SalesforceContactEvidence(encontrado_no_salesforce=True, contact_email=f"c{i}@cliente.com.br")
        for i in range(1, n + 1)
    })
    actor = user_repository.create_or_update_user(
        session, email="op@empresa.com.br", name="Operador", role=UserRole.OPERADOR, active=True
    )
    settings_repository.get_or_create_settings(session)
    session.commit()
    sync_service.run_synchronization(
        session,
        settings=settings,
        spreadsheets=FakeSpreadsheetProvider(
            build_synthetic_implantacao_xlsx(rows), build_synthetic_volumetria_csv(volumetria)
        ),
        crm_contacts=sf,
        rule_engine=get_rule_engine(),
        trigger_type=TriggerType.MANUAL,
        actor_user=actor,
    )
    return sf


def _linear_growth(costs: dict[int, int]) -> tuple[float, float]:
    """Custo marginal por item entre tamanhos consecutivos (n → 2n → 4n)."""
    sizes = sorted(costs)
    marginal = [(costs[b] - costs[a]) / (b - a) for a, b in pairwise(sizes)]
    return marginal[0], marginal[-1]


# --- Sincronização: O(N) ------------------------------------------------------------------


def test_sync_is_linear_and_calls_salesforce_once(test_settings: Settings) -> None:
    queries: dict[int, int] = {}
    work: dict[int, int] = {}
    for n in (10, 20, 40):
        with _fresh_session() as (session, engine):
            _sync(session, test_settings, n)
            # Mede a sincronização do dia a dia: a fila já existe e cada linha atualiza um item.
            with _count_queries(engine) as query_counter, _count_database_work(engine) as work_counter:
                sf = _sync(session, test_settings, n)
            queries[n], work[n] = query_counter[0], work_counter[0]
        # Um lote só para todos os CNPJs: N chamadas de rede seriam o gargalo real.
        assert sf.fetch_calls == 1

    first, last = _linear_growth(queries)
    # Custo por linha constante (linear) e pequeno (algumas consultas indexadas por linha).
    assert last <= first * 1.2, queries
    assert last <= 4, queries
    work_first, work_last = _linear_growth(work)
    assert work_last <= work_first * 1.5, work


# --- Prévia do lote: O(N) -----------------------------------------------------------------


def test_batch_preview_queries_grow_linearly(test_settings: Settings) -> None:
    queries: dict[int, int] = {}
    for n in (10, 20, 40):
        with _fresh_session() as (session, engine):
            _sync(session, test_settings, n)
            ids = [item.id for item in onboarding_repository.list_all_items(session)]
            with _count_queries(engine) as counter:
                build_batch_preview(
                    session, request=BatchPreviewRequest(item_ids=ids), salesforce_mode="stub"
                )
            queries[n] = counter[0]

    first, last = _linear_growth(queries)
    assert last <= first * 1.2, queries
    assert last <= 2, queries


# --- Listagem da fila: consultas O(1), dados O(N) -----------------------------------------


def test_queue_listing_uses_a_fixed_number_of_queries(test_settings: Settings) -> None:
    queries: dict[int, int] = {}
    returned: dict[int, int] = {}
    for n in (10, 40):
        with _fresh_session() as (session, engine):
            _sync(session, test_settings, n)
            with _count_queries(engine) as counter:
                items = onboarding_repository.list_items_filtered(
                    session, status_filter="OPEN_ALL", today=date(2026, 12, 6)
                )
                onboarding_repository.get_summary_counts(session, today=date(2026, 12, 6))
            queries[n], returned[n] = counter[0], len(items)

    assert queries[10] == queries[40], queries
    # Sem paginação no servidor: a resposta traz todos os itens do filtro.
    assert returned == {10: 10, 40: 40}


# --- Gravação na planilha: O(E + R), não O(E × R) ------------------------------------------


def _sheet_with_rows(rows: int) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Controle Implantação"
    ws.append(["CNPJ", "Pedido", "Produto", "Status", "Data Tombamento"])
    for i in range(1, rows + 1):
        ws.append([_cnpj(i), f"PED-{i}", "CIOT", "Pronto", None])
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _entries(count: int) -> list[WritebackEntry]:
    return [
        WritebackEntry(
            cnpj_normalized=_cnpj(i), order_number=f"PED-{i}", product="CIOT",
            target_status="Implantação finalizada", handoff_date=date(2026, 12, 6),
        )
        for i in range(1, count + 1)
    ]


@pytest.mark.parametrize("pending", [1, 50, 200])
def test_writeback_reads_each_sheet_row_once_regardless_of_pending_count(
    monkeypatch: pytest.MonkeyPatch, pending: int
) -> None:
    rows = 200
    reads = [0]
    real_normalize = excel_writeback.normalize_cnpj

    def counting_normalize(value):
        reads[0] += 1
        return real_normalize(value)

    monkeypatch.setattr(excel_writeback, "normalize_cnpj", counting_normalize)

    _, updated = excel_writeback.apply_writebacks_to_workbook_bytes(
        _sheet_with_rows(rows), sheet_name="Controle Implantação",
        entries=_entries(pending), fill_handoff_date=True,
    )

    assert updated == [1] * pending
    assert reads[0] == rows


# --- Filtro do e-mail: O(tamanho do texto) -------------------------------------------------


def test_email_filter_time_grows_linearly_with_text_size() -> None:
    chunk = '<p><strong>Olá</strong> {{contato}}, <a href="https://ok.example">link</a></p>'

    def median_time(repeat: int) -> float:
        body = chunk * repeat
        samples = []
        for _ in range(5):
            started = time.perf_counter()
            sanitize_body_template(body)
            samples.append(time.perf_counter() - started)
        return sorted(samples)[2]

    small, large = median_time(60), median_time(480)

    # 8x o texto: linear daria ~8x o tempo; quadrático, ~64x. Margem larga contra ruído.
    assert large / small < 24, (small, large)
