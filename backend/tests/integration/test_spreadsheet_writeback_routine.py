"""Rotina diária de gravação na planilha: lote único, falhas isoladas, fuso e permissões."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_integrations_dep
from app.config.settings import Settings, get_settings
from app.domain.enums import (
    AuthorizationType,
    TriggerType,
    UserRole,
    WritebackFailureState,
    WritebackStatus,
)
from app.domain.schemas import BatchExecuteRequest, SystemSettingsUpdate
from app.integrations.factory import IntegrationBundle
from app.main import create_app
from app.repositories import (
    onboarding_repository,
    settings_repository,
    user_repository,
    writeback_repository,
)
from app.repositories.database import get_db_session
from app.repositories.orm_models import Base, DispatchModel
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import (
    dispatch_service,
    spreadsheet_writeback_service,
    sync_service,
    writeback_service,
)
from app.services.spreadsheet_writeback_service import _local_send_date
from app.services.writeback_service import is_within_retry_window
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)

TZ = "America/Sao_Paulo"
CNPJS = ("11111111000111", "22222222000122")


def _dispatch_two_items(session: Session, settings: Settings, *, environment_mode: str = "PRODUCTION"):
    actor = user_repository.create_or_update_user(
        session, email="op@empresa.com.br", name="Operador", role=UserRole.OPERADOR, active=True
    )
    settings_repository.get_or_create_settings(session).environment_mode = environment_mode
    session.commit()

    rows = [
        {"Pedido": f"PED-{i}", "Cliente": f"Cliente {i}", "CNPJ": cnpj,
         "Status": "Pendente tombar para suporte", "Produto": "CIOT"}
        for i, cnpj in enumerate(CNPJS, start=1)
    ]
    volumetria = [(cnpj, f"Cliente {i}", "CIOT COM MF", "2026-11", "R$ 1,00", 3, "NDD")
                  for i, cnpj in enumerate(CNPJS, start=1)]
    sp = FakeSpreadsheetProvider(build_synthetic_implantacao_xlsx(rows), build_synthetic_volumetria_csv(volumetria))
    sf = FakeSalesforceProvider(contacts={
        cnpj: SalesforceContactEvidence(encontrado_no_salesforce=True, contact_email=f"c{i}@cliente.com.br")
        for i, cnpj in enumerate(CNPJS, start=1)
    })
    sync_service.run_synchronization(
        session, settings=settings, spreadsheets=sp, crm_contacts=sf, rule_engine=get_rule_engine(),
        trigger_type=TriggerType.MANUAL, actor_user=actor,
    )
    items = [
        onboarding_repository.get_by_composite_key(session, cnpj_normalized=c, order_number=f"PED-{i}", product="CIOT")
        for i, c in enumerate(CNPJS, start=1)
    ]
    dispatch_service.execute_batch_dispatch(
        session,
        request=BatchExecuteRequest(
            item_ids=[i.id for i in items], authorization_type=AuthorizationType.STANDARD,
            performed_by_name="Pessoa Teste",
        ),
        actor=actor,
        client_email_provider=sf,
        ip_address=None,
    )
    return sp


def _run(session: Session, sp: FakeSpreadsheetProvider):
    return spreadsheet_writeback_service.run_pending_writebacks(
        session, spreadsheets=sp, trigger_type=TriggerType.SCHEDULED, app_timezone=TZ
    )


def test_missing_row_fails_only_that_item_in_single_upload(db_session: Session, test_settings: Settings) -> None:
    sp = _dispatch_two_items(db_session, test_settings)
    sp.missing_row_cnpjs = {CNPJS[1]}

    summary = _run(db_session, sp)

    assert (summary.pending, summary.written, summary.failed) == (2, 1, 1)
    assert sp.batch_runs == 1
    failures = writeback_repository.list_failures(db_session, status=WritebackFailureState.OPEN.value)
    assert [f.cnpj_normalized for f in failures] == [CNPJS[1]]


def test_row_moved_to_protected_status_is_not_overwritten(db_session: Session, test_settings: Settings) -> None:
    sp = _dispatch_two_items(db_session, test_settings)
    sp.protected_row_cnpjs = {CNPJS[1]}

    summary = _run(db_session, sp)

    assert (summary.pending, summary.written, summary.failed) == (2, 1, 1)
    assert [w[0] for w in sp.writebacks] == [CNPJS[0]]
    failures = writeback_repository.list_failures(db_session, status=WritebackFailureState.OPEN.value)
    assert [f.cnpj_normalized for f in failures] == [CNPJS[1]]
    assert "Status protegido" in failures[0].last_error


def test_nothing_pending_does_not_touch_spreadsheet(db_session: Session, test_settings: Settings) -> None:
    sp = _dispatch_two_items(db_session, test_settings)
    _run(db_session, sp)

    second = _run(db_session, sp)

    assert (second.pending, second.written) == (0, 0)
    assert sp.batch_runs == 1


def test_test_mode_dispatches_are_never_written(db_session: Session, test_settings: Settings) -> None:
    sp = _dispatch_two_items(db_session, test_settings, environment_mode="TEST")

    assert spreadsheet_writeback_service.count_pending_writebacks(db_session) == 0
    assert _run(db_session, sp).pending == 0


def test_handoff_date_uses_company_timezone() -> None:
    # 01:30 UTC de 04/12 = 22:30 de 03/12 em Brasília: a data do tombamento é 03/12.
    dispatch = DispatchModel(sent_at=datetime(2026, 12, 4, 1, 30, tzinfo=timezone.utc))

    assert _local_send_date(dispatch, TZ).isoformat() == "2026-12-03"


@pytest.mark.parametrize("invalid", ["25:00", "19:60", "7:00", "99:99"])
def test_writeback_time_must_be_valid_hhmm(invalid: str) -> None:
    with pytest.raises(ValidationError):
        SystemSettingsUpdate(writeback_cron_time=invalid)


@pytest.mark.asyncio
async def test_only_coordination_can_run_writeback_now(test_settings: Settings) -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool, future=True)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    sp = FakeSpreadsheetProvider(build_synthetic_implantacao_xlsx([]), build_synthetic_volumetria_csv([]))

    def override_db():
        with factory() as s:
            yield s

    app = create_app(settings=test_settings, init_db=False)
    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_integrations_dep] = lambda: IntegrationBundle(
        spreadsheets=sp, crm_contacts=FakeSalesforceProvider(), client_email=FakeSalesforceProvider(), daily_mail=None
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        async def login(email: str, role: str) -> str:
            res = await client.post("/api/auth/dev-login", json={"email": email, "role": role})
            return res.json()["csrf_token"]

        op_csrf = await login("op@empresa.com.br", "OPERADOR")
        assert (await client.get("/api/spreadsheet-writeback/status")).status_code == 200
        denied = await client.post("/api/spreadsheet-writeback/run", headers={"X-CSRF-Token": op_csrf})
        assert denied.status_code == 403

        coord_csrf = await login("coord@empresa.com.br", "COORDENADOR")
        allowed = await client.post("/api/spreadsheet-writeback/run", headers={"X-CSRF-Token": coord_csrf})
        assert allowed.status_code == 200
        assert allowed.json() == {"pending": 0, "written": 0, "failed": 0, "error": None}


def test_written_dispatch_is_marked_success(db_session: Session, test_settings: Settings) -> None:
    sp = _dispatch_two_items(db_session, test_settings)

    _run(db_session, sp)

    statuses = {d.writeback_status for d in db_session.query(DispatchModel).all()}
    assert statuses == {WritebackStatus.SUCCESS.value}


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        ("19:00", True),   # início da janela (horário da gravação)
        ("23:30", True),
        ("03:00", True),   # depois da meia-noite
        ("07:14", True),
        ("07:15", False),  # sincronização da manhã: equipe começando
        ("10:00", False),  # expediente
        ("18:59", False),
    ],
)
def test_retry_window_spans_overnight(now: str, expected: bool) -> None:
    assert is_within_retry_window(time.fromisoformat(now), window_start="19:00", window_end="07:15") is expected


def test_retry_window_same_day() -> None:
    assert is_within_retry_window(time(13, 0), window_start="12:00", window_end="14:00") is True
    assert is_within_retry_window(time(15, 0), window_start="12:00", window_end="14:00") is False


def test_automatic_retry_skipped_during_business_hours(db_session: Session, test_settings: Settings) -> None:
    sp = _dispatch_two_items(db_session, test_settings)
    sp.fail_writeback_cnpjs = {CNPJS[0]}
    _run(db_session, sp)  # planilha travada: 2 falhas abertas
    sp.fail_writeback_cnpjs.clear()
    cfg = settings_repository.get_or_create_settings(db_session)
    # Janela que nunca contém "agora": do minuto seguinte até o próximo (60 s de largura).
    now = datetime.now(ZoneInfo(TZ))
    cfg.writeback_cron_time = (now + timedelta(minutes=1)).strftime("%H:%M")
    cfg.sync_cron_time = (now + timedelta(minutes=2)).strftime("%H:%M")
    db_session.commit()

    processed = writeback_service.run_scheduled_writeback_retries(db_session, spreadsheets=sp, app_timezone=TZ)

    assert processed == 0
    assert len(writeback_repository.list_failures(db_session, status=WritebackFailureState.OPEN.value)) == 2
