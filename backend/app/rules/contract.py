"""Contrato desacoplado entre dados normalizados e motor de regras de negócio."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, Field


class RuleVerdict(StrEnum):
    READY_FOR_HANDOFF = "READY_FOR_HANDOFF"
    STANDBY = "STANDBY"
    MANUAL_REQUIRED = "MANUAL_REQUIRED"
    BLOCKED = "BLOCKED"
    PROTECTED = "PROTECTED"
    FINALIZED = "FINALIZED"
    SKIPPED = "SKIPPED"
    NOT_FOUND = "NOT_FOUND"


class VolumetriaTipoResumo(BaseModel):
    tipo_operacao: str
    total_qtd: int
    total_valor: Decimal = Decimal("0")
    meses_referencia: list[str] = Field(default_factory=list)


class VolumetriaEvidence(BaseModel):
    cnpj_normalized: str
    encontrado_na_volumetria: bool
    operacoes_com_emissao: list[VolumetriaTipoResumo] = Field(default_factory=list)
    tipos_emitidos: set[str] = Field(default_factory=set)


class SalesforceContactEvidence(BaseModel):
    encontrado_no_salesforce: bool
    account_id: str | None = None
    contact_name: str | None = None
    contact_email: str | None = None
    extra_fields: dict[str, Any] = Field(default_factory=dict)


class RuleInput(BaseModel):
    cnpj_normalized: str
    order_number: str
    product: str
    client_name: str
    spreadsheet_status: str
    partner_name: str | None = None
    tms_name: str | None = None
    responsible_name: str | None = None
    volumetria: VolumetriaEvidence
    salesforce: SalesforceContactEvidence
    already_dispatched_in_prod: bool = False
    rule_params: dict[str, Any] = Field(default_factory=dict)
    evaluated_at: datetime


class RuleOutput(BaseModel):
    verdict: RuleVerdict
    rule_code: str
    reason: str
    can_select_standard: bool
    can_select_with_coordinator_auth: bool
    is_protected_from_auto_change: bool
    is_tms_excluded: bool = False
    required_operations: list[str] = Field(default_factory=list)
    confirmed_operations: list[str] = Field(default_factory=list)
    missing_operations: list[str] = Field(default_factory=list)
    evidences: dict[str, Any] = Field(default_factory=dict)


class RuleEngine(Protocol):
    """Interface plugável do motor de decisão de tombamento."""

    @property
    def engine_name(self) -> str: ...

    def evaluate(self, item: RuleInput) -> RuleOutput: ...
