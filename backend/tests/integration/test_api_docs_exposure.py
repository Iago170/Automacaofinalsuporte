"""A documentação interativa da API não pode ficar pública em produção."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.config.settings import Settings
from app.main import create_app

DOC_PATHS = ("/docs", "/redoc", "/openapi.json")


def _production_settings() -> Settings:
    return Settings(
        app_env="production",
        dev_local_auth_enabled=False,
        cookie_secure=True,
        spreadsheet_source="graph",
        session_secret_key="super-secret-prod-key-with-more-than-32-chars",
        entra_tenant_id="11111111-1111-1111-1111-111111111111",
        entra_client_id="22222222-2222-2222-2222-222222222222",
        entra_client_secret="secret-entra",
        database_url="postgresql+psycopg://u:p@host:5432/db?sslmode=require",
        initial_admin_email="chefe@empresa.com.br",
        scheduler_enabled=False,
    )


async def _status_codes(settings: Settings) -> dict[str, int]:
    app = create_app(settings, init_db=False)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return {path: (await client.get(path)).status_code for path in DOC_PATHS}


@pytest.mark.asyncio
async def test_api_docs_hidden_in_production() -> None:
    codes = await _status_codes(_production_settings())

    assert all(code == 404 for code in codes.values()), codes


@pytest.mark.asyncio
async def test_api_docs_available_in_development(test_settings: Settings) -> None:
    codes = await _status_codes(test_settings)

    assert all(code == 200 for code in codes.values()), codes
