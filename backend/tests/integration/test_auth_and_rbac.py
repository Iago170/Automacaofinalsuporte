"""Testes de integração de autenticação BFF, RBAC, CSRF e bloqueio dev em produção."""

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_integrations_dep
from app.config.settings import Settings, get_settings
from app.integrations.factory import IntegrationBundle
from app.integrations.graph_auth import GraphTokenProvider
from app.integrations.graph_mail import GraphMailClient
from app.main import create_app
from app.repositories import user_repository
from app.repositories.database import get_db_session
from app.repositories.orm_models import Base
from tests.conftest import (
    FakeSalesforceProvider,
    FakeSpreadsheetProvider,
    build_synthetic_implantacao_xlsx,
    build_synthetic_volumetria_csv,
)


def test_production_settings_rejects_dev_local_auth() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            dev_local_auth_enabled=True,
            cookie_secure=True,
            spreadsheet_source="graph",
            session_secret_key="super-secret-prod-key-with-more-than-32-chars",
            entra_tenant_id="11111111-1111-1111-1111-111111111111",
            entra_client_id="22222222-2222-2222-2222-222222222222",
            entra_client_secret="secret-entra",
            database_url="postgresql+psycopg://u:p@host:5432/db?sslmode=require",
        )


@pytest.mark.asyncio
async def test_rbac_and_csrf_enforced_across_endpoints(test_settings) -> None:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool, future=True
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = create_app(settings=test_settings, init_db=False)
    fake_sp = FakeSpreadsheetProvider(
        build_synthetic_implantacao_xlsx([]), build_synthetic_volumetria_csv([])
    )
    fake_sf = FakeSalesforceProvider()
    bundle = IntegrationBundle(
        spreadsheets=fake_sp,
        crm_contacts=fake_sf,
        client_email=fake_sf,
        daily_mail=GraphMailClient(test_settings, GraphTokenProvider(test_settings)),
    )

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_integrations_dep] = lambda: bundle

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Sem login -> 401
        res_unauth = await client.get("/api/onboarding-items")
        assert res_unauth.status_code == 401

        # 2. Login como VISUALIZADOR
        login_res = await client.post(
            "/api/auth/dev-login",
            json={"email": "viewer@empresa.com.br", "role": "VISUALIZADOR"},
        )
        assert login_res.status_code == 200
        csrf = login_res.json()["csrf_token"]

        assert (await client.get("/api/onboarding-items")).status_code == 200
        assert (await client.post("/api/onboarding-items/sync")).status_code == 403  # sem CSRF
        assert (
            await client.post("/api/onboarding-items/sync", headers={"X-CSRF-Token": csrf})
        ).status_code == 403

        # 3. Login como OPERADOR -> não pode alternar ambiente
        op_res = await client.post(
            "/api/auth/dev-login",
            json={"email": "operador@empresa.com.br", "role": "OPERADOR"},
        )
        op_csrf = op_res.json()["csrf_token"]
        assert (
            await client.post(
                "/api/settings/switch-environment",
                json={"environment_mode": "PRODUCTION", "confirmation_phrase": "ATIVAR PRODUCAO"},
                headers={"X-CSRF-Token": op_csrf},
            )
        ).status_code == 403

        # 4. Login como ADMIN -> frase errada retorna 400; frase correta retorna 200
        admin_res = await client.post(
            "/api/auth/dev-login",
            json={"email": "admin@empresa.com.br", "role": "ADMIN"},
        )
        admin_csrf = admin_res.json()["csrf_token"]
        assert (
            await client.post(
                "/api/settings/switch-environment",
                json={"environment_mode": "PRODUCTION", "confirmation_phrase": "ERRADA"},
                headers={"X-CSRF-Token": admin_csrf},
            )
        ).status_code == 400
        ok_switch = await client.post(
            "/api/settings/switch-environment",
            json={"environment_mode": "PRODUCTION", "confirmation_phrase": "ATIVAR PRODUCAO"},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert ok_switch.status_code == 200
        assert ok_switch.json()["environment_mode"] == "PRODUCTION"

        # 5. Usuário desativado perde acesso imediato (401)
        await client.post("/api/auth/dev-login", json={"email": "temp@empresa.com.br", "role": "OPERADOR"})
        with TestingSession() as s:
            temp_user = user_repository.get_user_by_email(s, "temp@empresa.com.br")
            assert temp_user is not None
            temp_user.active = False
            s.commit()
        assert (await client.get("/api/onboarding-items")).status_code == 401
