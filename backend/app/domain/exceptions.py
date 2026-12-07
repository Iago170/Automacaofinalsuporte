"""Exceções de domínio e integração com contexto claro para logs e API."""

from __future__ import annotations


class DomainError(Exception):
    """Erro base de regra de negócio ou validação de domínio."""

    status_code: int = 400
    error_code: str = "DOMAIN_ERROR"

    def __init__(self, message: str, *, status_code: int | None = None, error_code: str | None = None) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code


class UnauthorizedError(DomainError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ForbiddenError(DomainError):
    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(DomainError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(DomainError):
    status_code = 409
    error_code = "CONFLICT"


class EmailValidationError(DomainError):
    status_code = 422
    error_code = "INVALID_EMAIL"


class IntegrationError(DomainError):
    status_code = 502
    error_code = "INTEGRATION_ERROR"

    def __init__(self, message: str, *, http_status: int | None = None, service: str = "external") -> None:
        super().__init__(message, status_code=502, error_code=f"{service.upper()}_INTEGRATION_ERROR")
        self.http_status = http_status
        self.service = service
