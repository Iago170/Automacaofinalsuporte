"""Enumerações oficiais de domínio."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "ADMIN"
    COORDENADOR = "COORDENADOR"
    OPERADOR = "OPERADOR"
    VISUALIZADOR = "VISUALIZADOR"


class EnvironmentMode(StrEnum):
    TEST = "TEST"
    PRODUCTION = "PRODUCTION"


class TriggerType(StrEnum):
    SCHEDULED = "SCHEDULED"
    MANUAL = "MANUAL"


class SyncStatus(StrEnum):
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class OperationalStatus(StrEnum):
    READY_FOR_HANDOFF = "READY_FOR_HANDOFF"
    STANDBY = "STANDBY"
    MANUAL_REQUIRED = "MANUAL_REQUIRED"
    BLOCKED = "BLOCKED"
    PROTECTED = "PROTECTED"
    FINALIZED = "FINALIZED"
    DISPATCHED = "DISPATCHED"
    SKIPPED = "SKIPPED"
    ERROR = "ERROR"


class AuthorizationType(StrEnum):
    STANDARD = "STANDARD"
    COORDINATOR_AUTHORIZED = "COORDINATOR_AUTHORIZED"
    OPERATOR_AUTHORIZED = "OPERATOR_AUTHORIZED"
    MANUAL_EXCEPTION = "MANUAL_EXCEPTION"


class EmailDispatchStatus(StrEnum):
    SENT = "SENT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class BatchRunStatus(StrEnum):
    """Situação de um lote de disparo, que roda em segundo plano."""

    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    # Erro inesperado no meio do lote: os itens já processados ficam registrados.
    FAILED = "FAILED"
    # O servidor reiniciou com o lote em andamento; os itens restantes não foram enviados.
    INTERRUPTED = "INTERRUPTED"


class WritebackStatus(StrEnum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class WritebackFailureState(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"


class TmsIntegrationMode(StrEnum):
    INTEGRATED = "INTEGRATED"
    MANUAL = "MANUAL"
    PENDING_HOMOLOGATION = "PENDING_HOMOLOGATION"
