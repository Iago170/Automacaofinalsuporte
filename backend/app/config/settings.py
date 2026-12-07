"""Configurações da aplicação carregadas exclusivamente via variáveis de ambiente."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config.constants import PLACEHOLDER_INITIAL_ADMIN_EMAIL

_WEAK_SECRET_PREFIXES = ("troque-por", "changeme", "dev-secret", "secret")


class Settings(BaseSettings):
    """Parâmetros de ambiente validados com fail-fast para produção."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production"] = "development"
    app_timezone: str = "America/Sao_Paulo"
    backend_port: int = 8000
    frontend_origin: str = "http://localhost:5173"
    session_secret_key: str = Field(
        default="troque-por-uma-chave-secreta-forte-com-minimo-32-caracteres",
        min_length=32,
    )
    session_ttl_hours: int = 8
    cookie_secure: bool = False
    max_batch_size: int = 100

    # Banco de dados PostgreSQL
    database_url: str = "postgresql+psycopg://tombamento_app:troque_esta_senha@localhost:5432/tombamento_suporte"
    database_ssl_mode: str = "prefer"

    # Microsoft Entra ID (OIDC / BFF)
    entra_tenant_id: str = "00000000-0000-0000-0000-000000000000"
    entra_client_id: str = "00000000-0000-0000-0000-000000000000"
    entra_client_secret: str = ""
    entra_redirect_uri: str = "http://localhost:8000/api/auth/callback"
    initial_admin_email: str = PLACEHOLDER_INITIAL_ADMIN_EMAIL
    # Login sem senha (escolhe e-mail e papel). Desligado por padrão: só pode ser ligado
    # explicitamente e apenas com APP_ENV=development (ver validate_production_security).
    dev_local_auth_enabled: bool = False

    # Microsoft Graph API (SharePoint + Mail)
    spreadsheet_source: Literal["graph", "local"] = "local"
    graph_tenant_id: str = "00000000-0000-0000-0000-000000000000"
    graph_client_id: str = "00000000-0000-0000-0000-000000000000"
    graph_client_secret: str = ""
    graph_sharepoint_site_id: str = ""
    graph_sharepoint_drive_id: str = ""
    graph_implantacao_file_path: str = "/Implantacao/Implantações.xlsx"
    graph_implantacao_sheet_name: str = "Controle Implantação"
    graph_volumetria_file_path: str = "/Volumetria/Relatório Volumetria Clientes.csv"
    graph_mail_sender_upn: str = "automacao-suporte@suaempresa.com.br"
    graph_mail_mode: Literal["live", "log_only"] = "log_only"

    local_implantacao_path: str = "./planilhas/Implantações (3).xlsx"
    local_volumetria_path: str = "./planilhas/Relatório Volumetria Clientes (1).csv"
    local_writeback_output_path: str = "./data/Implantacoes_writeback_working.xlsx"

    # Salesforce API (pré-pronto)
    salesforce_mode: Literal["stub", "live"] = "stub"
    salesforce_auth_flow: Literal["client_credentials", "jwt_bearer"] = "client_credentials"
    salesforce_login_url: str = "https://login.salesforce.com"
    salesforce_instance_url: str = ""
    salesforce_api_version: str = "v61.0"
    salesforce_client_id: str = ""
    salesforce_client_secret: str = ""
    salesforce_username: str = ""
    salesforce_private_key_path: str = ""
    salesforce_cnpj_field: str = "CNPJ__c"
    salesforce_email_sender_address: str = ""

    # Defaults operacionais
    default_environment_mode: Literal["TEST", "PRODUCTION"] = "TEST"
    default_test_recipient_email: str = "teste-tombamento@suaempresa.com.br"
    default_coordinator_email: str = "coordenador@suaempresa.com.br"
    default_sync_cron_time: str = "07:15"
    default_daily_report_cron_time: str = "18:00"
    # Gravação em lote na planilha: fim do dia, quando a equipe não está editando.
    default_writeback_cron_time: str = "19:00"
    http_timeout_seconds: float = 30.0
    scheduler_enabled: bool = True

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Bloqueia inicialização insegura (dev-login fora de development e produção mal configurada)."""
        # Staging/homologação ficam acessíveis na rede interna: dev-login lá = ADMIN sem senha.
        if self.dev_local_auth_enabled and self.app_env != "development":
            raise ValueError(
                f"DEV_LOCAL_AUTH_ENABLED deve ser false com APP_ENV={self.app_env} "
                "(permitido apenas em development)."
            )
        if self.app_env != "production":
            return self

        if not self.cookie_secure:
            raise ValueError("COOKIE_SECURE deve ser true em produção.")
        if self.spreadsheet_source == "local":
            raise ValueError("SPREADSHEET_SOURCE=local não é permitido em produção.")
        if self.session_secret_key.lower().startswith(_WEAK_SECRET_PREFIXES):
            raise ValueError("SESSION_SECRET_KEY padrão/fraca não é permitida em produção.")
        if not self.entra_client_secret or self.entra_tenant_id.startswith("00000000"):
            raise ValueError("Credenciais do Microsoft Entra ID são obrigatórias em produção.")
        if self.initial_admin_email.strip().lower() == PLACEHOLDER_INITIAL_ADMIN_EMAIL:
            raise ValueError("INITIAL_ADMIN_EMAIL deve ser o e-mail corporativo real do primeiro administrador.")
        if "sslmode=require" not in self.database_url and self.database_ssl_mode != "require":
            raise ValueError("Exige-se TLS/SSL (sslmode=require) na conexão PostgreSQL em produção.")
        return self

    @property
    def dev_login_available(self) -> bool:
        """Única fonte de verdade sobre o login local de desenvolvimento estar disponível."""
        return self.dev_local_auth_enabled and self.app_env == "development"

    def resolve_local_path(self, raw_path: str) -> Path:
        """Resolve caminho relativo tomando a raiz do projeto como referência quando existir."""
        candidate = Path(raw_path)
        if candidate.is_absolute() or candidate.exists():
            return candidate
        project_root = Path(__file__).resolve().parents[3]
        rooted = project_root / raw_path
        return rooted if rooted.exists() else candidate


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna instância cacheada de Settings."""
    return Settings()
