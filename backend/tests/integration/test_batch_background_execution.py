"""Lote de disparo em segundo plano: progresso, um lote por vez e recuperação de falhas."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_batch_runner, get_integrations_dep
from app.config.settings import Settings, get_settings
from app.domain.enums import (
    AuthorizationType,
    BatchRunStatus,
    EnvironmentMode,
    TriggerType,
    UserRole,
)
from app.domain.exceptions import ConflictError
from app.domain.schemas import BatchExecuteRequest, EnvironmentSwitchRequest
from app.integrations.factory import IntegrationBundle
from app.integrations.graph_auth import GraphTokenProvider
from app.integrations.graph_mail import GraphMailClient
from app.main import create_app
from app.repositories import (
    dispatch_repository,
    onboarding_repository,
    settings_repository,
    user_repository,
)
from app.repositories.database import get_db_session
from app.repositories.orm_models import AuditLogModel, Base, DispatchBatchModel, UserModel
from app.rules.contract import SalesforceContactEvidence
from app.rules.registry import get_rule_engine
from app.services import dispatch_service, settings_service, sync_service
from app.services.dispatch_service import BatchJob
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)

CNPJS = ["11111111000111", "22222222000122", "33333333000133"]


def _seed_ready_items(
    session: Session, settings: Settings, *, environment_mode: str
) -> tuple[UserModel, list, FakeSalesforceProvider]:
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
    volumetria = [
        (cnpj, f"Cliente {i}", "CIOT COM MF", "2026-11", "R$ 100,00", 5, "NDDCARGO")
        for i, cnpj in enumerate(CNPJS, start=1)
    ]
    sf = FakeSalesforceProvider(contacts={
        cnpj: SalesforceContactEvidence(encontrado_no_salesforce=True, contact_email=f"c{i}@cliente.com.br")
        for i, cnpj in enumerate(CNPJS, start=1)
    })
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
    items = [
        onboarding_repository.get_by_composite_key(
            session, cnpj_normalized=cnpj, order_number=f"PED-{i}", product="CIOT"
        )
        for i, cnpj in enumerate(CNPJS, start=1)
    ]
    assert all(items)
    return actor, items, sf


def _start(session: Session, actor: UserModel, items: list, **request_fields) -> BatchJob:
    return dispatch_service.start_batch_dispatch(
        session,
        request=BatchExecuteRequest(
            item_ids=[i.id for i in items], authorization_type=AuthorizationType.STANDARD, **request_fields
        ),
        actor=actor,
        ip_address="127.0.0.1",
    )


def test_second_batch_is_refused_while_one_is_running(db_session, test_settings) -> None:
    actor, items, _sf = _seed_ready_items(db_session, test_settings, environment_mode="PRODUCTION")
    _start(db_session, actor, items[:1])

    with pytest.raises(ConflictError, match="lote em andamento"):
        _start(db_session, actor, items[1:])


def test_environment_change_before_run_fails_batch_without_sending(db_session, test_settings) -> None:
    actor, items, sf = _seed_ready_items(db_session, test_settings, environment_mode="TEST")
    job = _start(db_session, actor, items, performed_by_name="Fulano Teste")

    # Alguém troca para Produção entre o registro e o início do envio.
    settings_repository.get_or_create_settings(db_session).environment_mode = "PRODUCTION"
    db_session.commit()
    dispatch_service.run_batch_dispatch(db_session, job, client_email_provider=sf)

    batch = db_session.get(DispatchBatchModel, job.batch_id)
    assert batch.status == BatchRunStatus.FAILED.value
    assert "ambiente" in (batch.failure_message or "").lower()
    assert sf.sent_requests == []


def test_environment_switch_is_blocked_while_batch_runs(db_session, test_settings) -> None:
    actor, items, sf = _seed_ready_items(db_session, test_settings, environment_mode="TEST")
    job = _start(db_session, actor, items, performed_by_name="Fulano Teste")
    switch = EnvironmentSwitchRequest(
        environment_mode=EnvironmentMode.PRODUCTION, confirmation_phrase="ATIVAR PRODUCAO"
    )

    with pytest.raises(ConflictError):
        settings_service.switch_environment_mode(db_session, payload=switch, actor=actor, ip_address=None)

    dispatch_service.run_batch_dispatch(db_session, job, client_email_provider=sf)
    settings_service.switch_environment_mode(db_session, payload=switch, actor=actor, ip_address=None)
    assert settings_repository.get_or_create_settings(db_session).environment_mode == "PRODUCTION"


def test_unexpected_error_mid_batch_keeps_processed_items_and_frees_the_queue(
    db_session, test_settings, monkeypatch
) -> None:
    actor, items, sf = _seed_ready_items(db_session, test_settings, environment_mode="PRODUCTION")
    job = _start(db_session, actor, items)

    real_process = dispatch_service._process_single_item
    calls = {"n": 0}

    def explode_on_second(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("falha inesperada")
        return real_process(*args, **kwargs)

    monkeypatch.setattr(dispatch_service, "_process_single_item", explode_on_second)
    dispatch_service.run_batch_dispatch(db_session, job, client_email_provider=sf)

    progress = dispatch_service.get_batch_progress(db_session, job.batch_id)
    assert progress.status == BatchRunStatus.FAILED
    assert progress.processed_count == 1
    assert len(progress.results) == 1
    assert "falha inesperada" not in (progress.failure_message or "")  # detalhe interno só no log
    assert len(sf.sent_requests) == 1
    audit = db_session.scalar(select(AuditLogModel).where(AuditLogModel.event_type == "BATCH_FAILED"))
    assert audit is not None

    # O lote encerrado libera a fila para um novo envio.
    monkeypatch.setattr(dispatch_service, "_process_single_item", real_process)
    _start(db_session, actor, items[2:])


def test_restart_marks_running_batch_interrupted(db_session, test_settings) -> None:
    actor, items, _sf = _seed_ready_items(db_session, test_settings, environment_mode="PRODUCTION")
    job = _start(db_session, actor, items)

    assert dispatch_repository.mark_running_batches_interrupted(db_session, message="reiniciou") == 1
    db_session.commit()

    batch = db_session.get(DispatchBatchModel, job.batch_id)
    assert batch.status == BatchRunStatus.INTERRUPTED.value
    assert batch.finished_at is not None
    _start(db_session, actor, items)  # a fila foi liberada


@pytest.mark.asyncio
async def test_api_returns_immediately_and_reports_progress_until_done(test_settings) -> None:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool, future=True
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with TestingSession() as seed:
        _actor, items, sf = _seed_ready_items(seed, test_settings, environment_mode="PRODUCTION")
        item_ids = [str(i.id) for i in items]

    queued: list[BatchJob] = []
    app = create_app(settings=test_settings, init_db=False)

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_integrations_dep] = lambda: IntegrationBundle(
        spreadsheets=FakeSpreadsheetProvider(b"", b""),
        crm_contacts=sf,
        client_email=sf,
        daily_mail=GraphMailClient(test_settings, GraphTokenProvider(test_settings)),
    )
    # Guarda o lote em vez de rodar numa thread: o teste decide quando ele é processado.
    app.dependency_overrides[get_batch_runner] = lambda: (lambda job, _provider: queued.append(job))

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        login = await client.post(
            "/api/auth/dev-login", json={"email": "op2@empresa.com.br", "role": "OPERADOR"}
        )
        headers = {"X-CSRF-Token": login.json()["csrf_token"]}

        started = await client.post(
            "/api/batches/execute",
            json={"item_ids": item_ids, "authorization_type": "STANDARD"},
            headers=headers,
        )
        assert started.status_code == 202
        body = started.json()
        assert body["status"] == "RUNNING"
        assert (body["total_items"], body["processed_count"], body["results"]) == (3, 0, [])
        assert sf.sent_requests == []  # nada enviado dentro da requisição

        active = (await client.get("/api/batches/active")).json()
        assert active["batch_id"] == body["batch_id"]

        again = await client.post(
            "/api/batches/execute",
            json={"item_ids": item_ids, "authorization_type": "STANDARD"},
            headers=headers,
        )
        assert again.status_code == 409

        with TestingSession() as worker_session:
            dispatch_service.run_batch_dispatch(worker_session, queued[0], client_email_provider=sf)

        done = (await client.get(f"/api/batches/{body['batch_id']}")).json()
        assert done["status"] == "COMPLETED"
        assert (done["processed_count"], done["success_count"]) == (3, 3)
        assert sorted(r["order_number"] for r in done["results"]) == ["PED-1", "PED-2", "PED-3"]
        assert (await client.get("/api/batches/active")).json() is None
        assert len(sf.sent_requests) == 3
