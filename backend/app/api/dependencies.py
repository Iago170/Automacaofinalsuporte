"""Dependências de autenticação BFF, RBAC, proteção CSRF e rate limiting."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.config.constants import (
    AUTH_RATE_LIMIT_MAX_ATTEMPTS,
    AUTH_RATE_LIMIT_WINDOW_SECONDS,
    DISPATCH_RATE_LIMIT_MAX_ATTEMPTS,
    DISPATCH_RATE_LIMIT_WINDOW_SECONDS,
)
from app.config.settings import Settings, get_settings
from app.domain.enums import UserRole
from app.domain.exceptions import DomainError, ForbiddenError, UnauthorizedError
from app.integrations.factory import IntegrationBundle, build_integrations
from app.repositories.database import get_db_session
from app.repositories.orm_models import UserModel, UserSessionModel
from app.services import auth_service
from app.services.batch_runner import BatchRunner, submit_batch_job

SESSION_COOKIE_NAME = "tombamento_session"


@dataclass(slots=True)
class AuthContext:
    user: UserModel
    session_record: UserSessionModel
    ip_address: str | None


class SlidingWindowRateLimiter:
    """Rate limiter em memória por IP + rota para rotas críticas (auth/disparo)."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets[key]
            cutoff = now - window_seconds
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                raise DomainError(
                    "Muitas requisições em sequência. Aguarde alguns segundos e tente novamente.",
                    status_code=429,
                    error_code="RATE_LIMITED",
                )
            bucket.append(now)


_rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str | None:
    """IP do cliente para rate limit e auditoria.

    Nunca lê X-Forwarded-For diretamente: o cabeçalho é controlado pelo cliente e permitia
    burlar o rate limit e forjar o IP gravado na auditoria. Atrás de proxy, o Uvicorn
    (--proxy-headers) reescreve request.client apenas quando a conexão vem de um IP
    listado em FORWARDED_ALLOW_IPS.
    """
    return request.client.host if request.client else None


def rate_limit_auth(request: Request) -> None:
    ip = get_client_ip(request) or "unknown"
    _rate_limiter.check(f"auth:{ip}", AUTH_RATE_LIMIT_MAX_ATTEMPTS, AUTH_RATE_LIMIT_WINDOW_SECONDS)


def rate_limit_dispatch(request: Request) -> None:
    ip = get_client_ip(request) or "unknown"
    _rate_limiter.check(
        f"dispatch:{ip}", DISPATCH_RATE_LIMIT_MAX_ATTEMPTS, DISPATCH_RATE_LIMIT_WINDOW_SECONDS
    )


def get_integrations_dep(settings: Settings = Depends(get_settings)) -> IntegrationBundle:
    return build_integrations(settings)


def get_batch_runner() -> BatchRunner:
    """Quem processa o lote em segundo plano; os testes trocam por uma execução direta."""
    return submit_batch_job


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    resolved = auth_service.resolve_session_user(db, settings, raw_token)
    if resolved is None:
        raise UnauthorizedError("Sessão inválida ou expirada. Faça login corporativo.")
    user, sess = resolved
    return AuthContext(user=user, session_record=sess, ip_address=get_client_ip(request))


def verify_csrf(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> AuthContext:
    """Exige token CSRF válido vinculado à sessão em todas as requisições mutáveis."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return auth
    if not x_csrf_token or not hmac.compare_digest(x_csrf_token, auth.session_record.csrf_token):
        raise ForbiddenError("Token CSRF ausente ou inválido.")
    return auth


def require_roles(*allowed_roles: UserRole) -> Callable[[AuthContext], AuthContext]:
    """Dependency RBAC que verifica papel do usuário ativo no PostgreSQL."""
    allowed_set = {role.value for role in allowed_roles}

    def _checker(auth: AuthContext = Depends(verify_csrf)) -> AuthContext:
        if not auth.user.active:
            raise ForbiddenError("Usuário inativo.")
        if auth.user.role not in allowed_set:
            raise ForbiddenError(
                f"Permissão insuficiente para o perfil '{auth.user.role}'."
            )
        return auth

    return _checker
