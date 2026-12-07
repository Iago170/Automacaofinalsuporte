"""Configuração de logs estruturados com redação automática de dados sensíveis."""

from __future__ import annotations

import logging
from collections.abc import Mapping, MutableMapping
from typing import Any

import structlog

_SENSITIVE_KEYWORDS = (
    "token",
    "secret",
    "password",
    "senha",
    "authorization",
    "cookie",
    "private_key",
    "client_secret",
    "code_verifier",
)


def _redact_mapping(data: Mapping[str, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for key, value in data.items():
        lower_key = key.lower()
        if any(marker in lower_key for marker in _SENSITIVE_KEYWORDS):
            sanitized[key] = "***REDACTED***"
        elif isinstance(value, dict):
            sanitized[key] = _redact_mapping(value)
        else:
            sanitized[key] = value
    return sanitized


def redact_sensitive_processor(
    _logger: Any, _method_name: str, event_dict: MutableMapping[str, Any]
) -> Mapping[str, Any]:
    """Processador structlog que mascara chaves sensíveis antes de gravar o log."""
    return _redact_mapping(event_dict)


def configure_logging(app_env: str = "development") -> None:
    """Inicializa logging JSON estruturado via structlog."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    renderer: Any = (
        structlog.processors.JSONRenderer()
        if app_env == "production"
        else structlog.dev.ConsoleRenderer(colors=False)
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            redact_sensitive_processor,
            renderer,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
