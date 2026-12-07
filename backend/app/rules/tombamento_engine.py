"""Implementação oficial das regras de negócio de tombamento e filtro de exclusão de TMS."""

from __future__ import annotations

from typing import Any

from app.config.constants import (
    PRODUCT_REQUIRED_EMISSIONS,
    STATUS_EMISSION_ELIGIBLE,
    STATUS_FINALIZADA,
    STATUS_IGNORED_QUEUE,
    STATUS_NDDPAY_MARKER,
    STATUS_PENDENTE_TOMBAR,
    STATUS_PROTECTED_EXACT,
)
from app.rules.contract import RuleInput, RuleOutput, RuleVerdict


def _build_evidences(item: RuleInput, excluded_tms_upper: set[str]) -> dict[str, Any]:
    return {
        "cnpj_normalized": item.cnpj_normalized,
        "order_number": item.order_number,
        "product": item.product,
        "tms_name": item.tms_name,
        "tms_excluded_filter_active": bool(
            item.tms_name and item.tms_name.strip().upper() in excluded_tms_upper
        ),
        "encontrado_na_volumetria": item.volumetria.encontrado_na_volumetria,
        "tipos_emitidos": sorted(item.volumetria.tipos_emitidos),
        "operacoes_com_emissao": [
            {
                "tipo_operacao": op.tipo_operacao,
                "total_qtd": op.total_qtd,
                "total_valor": str(op.total_valor),
                "meses_referencia": op.meses_referencia,
            }
            for op in item.volumetria.operacoes_com_emissao
        ],
        "encontrado_no_salesforce": item.salesforce.encontrado_no_salesforce,
        "salesforce_contact_email": item.salesforce.contact_email,
    }


def _check_product_emission(
    product: str, emitted_types: set[str]
) -> tuple[bool, list[str], list[str], list[str]]:
    """Valida se todos os produtos contratados possuem emissão Qtd > 0 na volumetria."""
    requirements = PRODUCT_REQUIRED_EMISSIONS.get(product.strip())
    if not requirements:
        return False, [], sorted(emitted_types), [f"Produto não mapeado ({product})"]

    required_labels: list[str] = []
    confirmed: list[str] = []
    missing: list[str] = []

    for option_group in requirements:
        label = " ou ".join(sorted(option_group))
        required_labels.append(label)
        matched = sorted(option_group & emitted_types)
        if matched:
            confirmed.extend(matched)
        else:
            missing.append(label)

    return len(missing) == 0, required_labels, sorted(set(confirmed)), missing


def _parse_excluded_tms(rule_params: dict[str, Any]) -> set[str]:
    raw_list = rule_params.get("excluded_tms") or []
    return {str(name).strip().upper() for name in raw_list if str(name).strip()}


class TombamentoRuleEngine:
    """Motor de decisão baseado na skill regras-negocio-tombamento + filtro de exclusão de TMS."""

    @property
    def engine_name(self) -> str:
        return "tombamento_v1_skill"

    def evaluate(self, item: RuleInput) -> RuleOutput:
        status = item.spreadsheet_status.strip()
        product = item.product.strip()
        excluded_tms_upper = _parse_excluded_tms(item.rule_params)
        evidences = _build_evidences(item, excluded_tms_upper)

        # Prioridade 1: registros - nddPay nunca entram no lote padrão. Decisão do negócio
        # (2026-12-03): podem ser tombados como exceção, com motivo e autor gravados na auditoria.
        if STATUS_NDDPAY_MARKER in status.lower():
            return RuleOutput(
                verdict=RuleVerdict.MANUAL_REQUIRED,
                rule_code="PROTECTED_NDDPAY",
                reason="Status '- nddPay': só pode ser tombado como exceção, informando o motivo.",
                can_select_standard=False,
                can_select_with_coordinator_auth=True,
                is_protected_from_auto_change=True,
                evidences=evidences,
            )

        # Prioridade 2: Protegidos VIP / Em Hypercare (automação não usa nem altera Em Hypercare)
        if status in STATUS_PROTECTED_EXACT:
            return RuleOutput(
                verdict=RuleVerdict.PROTECTED,
                rule_code="PROTECTED_VIP_OR_HYPERCARE",
                reason=f"Status '{status}' é protegido contra alterações automáticas.",
                can_select_standard=False,
                can_select_with_coordinator_auth=False,
                is_protected_from_auto_change=True,
                evidences=evidences,
            )

        # Prioridade 3: Já finalizado na planilha
        if status == STATUS_FINALIZADA:
            return RuleOutput(
                verdict=RuleVerdict.FINALIZED,
                rule_code="ALREADY_FINALIZED",
                reason="Cliente já marcado como 'Implantação finalizada' na planilha.",
                can_select_standard=False,
                can_select_with_coordinator_auth=False,
                is_protected_from_auto_change=False,
                evidences=evidences,
            )

        # Prioridade 4: Status ignorados na fila de tombamento
        if status in STATUS_IGNORED_QUEUE or not status:
            return RuleOutput(
                verdict=RuleVerdict.SKIPPED,
                rule_code="STATUS_IGNORED",
                reason=f"Status '{status or 'Vazio'}' fora da fila de tombamento.",
                can_select_standard=False,
                can_select_with_coordinator_auth=True,
                is_protected_from_auto_change=False,
                evidences=evidences,
            )

        return self._evaluate_active_statuses(item, status, product, excluded_tms_upper, evidences)

    def _evaluate_active_statuses(
        self,
        item: RuleInput,
        status: str,
        product: str,
        excluded_tms_upper: set[str],
        evidences: dict[str, Any],
    ) -> RuleOutput:
        emission_ok, required_ops, confirmed_ops, missing_ops = _check_product_emission(
            product, item.volumetria.tipos_emitidos
        )
        tms_clean = (item.tms_name or "").strip()
        is_tms_excluded = bool(tms_clean and tms_clean.upper() in excluded_tms_upper)

        # Filtro de exclusão de TMS: selecionados no filtro NÃO aparecem para tombar na fila padrão
        if is_tms_excluded and (status == STATUS_PENDENTE_TOMBAR or status in STATUS_EMISSION_ELIGIBLE):
            return RuleOutput(
                verdict=RuleVerdict.BLOCKED,
                rule_code="EXCLUDED_BY_TMS_FILTER",
                reason=f"TMS '{tms_clean}' marcado no filtro de exclusão para não tombar.",
                can_select_standard=False,
                can_select_with_coordinator_auth=True,
                is_protected_from_auto_change=False,
                is_tms_excluded=True,
                required_operations=required_ops,
                confirmed_operations=confirmed_ops,
                missing_operations=missing_ops,
                evidences=evidences,
            )

        if status == STATUS_PENDENTE_TOMBAR:
            if emission_ok:
                return RuleOutput(
                    verdict=RuleVerdict.READY_FOR_HANDOFF,
                    rule_code="READY_PENDING_HANDOFF_CONFIRMED",
                    reason="Status 'Pendente tombar para suporte' com emissão comprovada na volumetria.",
                    can_select_standard=True,
                    can_select_with_coordinator_auth=True,
                    is_protected_from_auto_change=False,
                    required_operations=required_ops,
                    confirmed_operations=confirmed_ops,
                    missing_operations=[],
                    evidences=evidences,
                )
            return RuleOutput(
                verdict=RuleVerdict.BLOCKED,
                rule_code="BLOCKED_INCONSISTENT_NO_EMISSION",
                reason=(
                    "Status Inconsistente / Sem Emissão: marcado como 'Pendente tombar para suporte', "
                    f"mas falta comprovação na volumetria para: {', '.join(missing_ops)}."
                ),
                can_select_standard=False,
                can_select_with_coordinator_auth=True,
                is_protected_from_auto_change=False,
                required_operations=required_ops,
                confirmed_operations=confirmed_ops,
                missing_operations=missing_ops,
                evidences=evidences,
            )

        if status in STATUS_EMISSION_ELIGIBLE:
            if emission_ok:
                return RuleOutput(
                    verdict=RuleVerdict.READY_FOR_HANDOFF,
                    rule_code="READY_DIRECT_FROM_EMISSION",
                    reason=(
                        f"Emissão completa comprovada na volumetria para '{product}' a partir de '{status}'; "
                        "liberado diretamente para tombamento (sem Em Hypercare)."
                    ),
                    can_select_standard=True,
                    can_select_with_coordinator_auth=True,
                    is_protected_from_auto_change=False,
                    required_operations=required_ops,
                    confirmed_operations=confirmed_ops,
                    missing_operations=[],
                    evidences=evidences,
                )
            return RuleOutput(
                verdict=RuleVerdict.STANDBY,
                rule_code="STANDBY_AWAITING_FULL_EMISSION",
                reason=f"Em acompanhamento ({status}): aguardando emissão de {', '.join(missing_ops)}.",
                can_select_standard=False,
                can_select_with_coordinator_auth=True,
                is_protected_from_auto_change=False,
                required_operations=required_ops,
                confirmed_operations=confirmed_ops,
                missing_operations=missing_ops,
                evidences=evidences,
            )

        return RuleOutput(
            verdict=RuleVerdict.NOT_FOUND,
            rule_code="UNKNOWN_SPREADSHEET_STATUS",
            reason=f"Status não mapeado na planilha: '{status}'.",
            can_select_standard=False,
            can_select_with_coordinator_auth=True,
            is_protected_from_auto_change=False,
            required_operations=required_ops,
            confirmed_operations=confirmed_ops,
            missing_operations=missing_ops,
            evidences=evidences,
        )
