"""Ponto de entrada FastAPI da Automação Assistida de Tombamento para o Suporte."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import DBAPIError

from app.api.middleware import SecurityHeadersMiddleware, register_exception_handlers
from app.api.routes import (
    audit,
    auth,
    batches,
    health,
    onboarding,
    reports,
    spreadsheet_writeback,
    tms,
    users,
    writebacks,
)
from app.api.routes import (
    settings as settings_routes,
)
from app.config.logging import configure_logging, get_logger
from app.config.settings import Settings, get_settings
from app.repositories import settings_repository
from app.repositories.database import get_engine, get_session_factory, is_connected_as_superuser
from app.repositories.email_template_guard import install_email_template_guard
from app.repositories.orm_models import Base
from app.scheduler.jobs import start_scheduler, stop_scheduler
from app.services.batch_runner import recover_interrupted_batches

_logger = get_logger(__name__)

def _assert_least_privilege_database(cfg: Settings) -> None:
    """Fail-fast em produção se a API estiver conectada como superusuário do PostgreSQL.

    Por quê: com superusuário, qualquer falha na API vira controle total do banco
    (inclusive COPY ... TO PROGRAM). DDL deve rodar só nas migrations, com outra credencial.
    """
    if cfg.app_env != "production":
        return
    with get_session_factory()() as session:
        if is_connected_as_superuser(session):
            raise RuntimeError(
                "DATABASE_URL usa role superusuário em produção. "
                "Use a role restrita da aplicação (ex.: tombamento_app)."
            )


def _ensure_sqlite_email_template_guard() -> None:
    """Banco SQLite de desenvolvimento criado antes do gatilho: create_all não o recria.

    No PostgreSQL quem cria o gatilho é a migração 0005 (a role da aplicação não é dona
    das tabelas e não pode criar gatilhos).
    """
    engine = get_engine()
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as connection:
        install_email_template_guard(connection)


def create_app(settings: Settings | None = None, *, init_db: bool = True) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        configure_logging(cfg.app_env)
        if init_db:
            _assert_least_privilege_database(cfg)
            if cfg.app_env != "production":
                Base.metadata.create_all(bind=get_engine())
                _ensure_sqlite_email_template_guard()
            with get_session_factory()() as session:
                settings_row = settings_repository.get_or_create_settings(session)
                settings_repository.upgrade_untouched_email_defaults(session, settings_row)
                try:
                    session.commit()
                except DBAPIError:
                    # Gatilho do modelo de e-mail recusou (o último editor das configurações
                    # foi desativado): mantém o texto atual em vez de impedir a API de subir.
                    session.rollback()
                    _logger.warning("email_defaults_upgrade_refused_by_db_guard")
            recover_interrupted_batches()
            if cfg.scheduler_enabled:
                start_scheduler()
        try:
            yield
        finally:
            if init_db and cfg.scheduler_enabled:
                stop_scheduler()

    # Em produção a documentação interativa fica desligada: ela é pública (sem login) e
    # entrega o mapa completo de rotas e payloads a quem estiver fazendo reconhecimento.
    expose_api_docs = cfg.app_env != "production"
    app = FastAPI(
        title="Automação Assistida de Tombamento para o Suporte",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if expose_api_docs else None,
        redoc_url="/redoc" if expose_api_docs else None,
        openapi_url="/openapi.json" if expose_api_docs else None,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Correlation-ID"],
    )
    register_exception_handlers(app)

    app.include_router(auth.router)
    app.include_router(onboarding.router)
    app.include_router(batches.router)
    app.include_router(writebacks.router)
    app.include_router(spreadsheet_writeback.router)
    app.include_router(reports.router)
    app.include_router(audit.router)
    app.include_router(settings_routes.router)
    app.include_router(users.router)
    app.include_router(tms.router)
    app.include_router(health.router)

    return app


app = create_app()
