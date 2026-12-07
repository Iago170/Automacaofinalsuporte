"""Testes unitários do motor de regras TombamentoRuleEngine e filtro de TMS."""

from datetime import datetime, timezone

from app.rules.contract import (
    RuleInput,
    RuleVerdict,
    SalesforceContactEvidence,
    VolumetriaEvidence,
)
from app.rules.tombamento_engine import TombamentoRuleEngine


def _make_input(
    *,
    status: str,
    product: str = "CIOT",
    tipos_emitidos: set[str] | None = None,
    tms_name: str | None = "NDD",
    excluded_tms: list[str] | None = None,
) -> RuleInput:
    tipos = tipos_emitidos or set()
    return RuleInput(
        cnpj_normalized="12345678000190",
        order_number="PED-1",
        product=product,
        client_name="Cliente Teste",
        spreadsheet_status=status,
        tms_name=tms_name,
        volumetria=VolumetriaEvidence(
            cnpj_normalized="12345678000190",
            encontrado_na_volumetria=bool(tipos),
            tipos_emitidos=tipos,
        ),
        salesforce=SalesforceContactEvidence(
            encontrado_no_salesforce=True,
            contact_email="contato@cliente.com.br",
        ),
        rule_params={"excluded_tms": excluded_tms or []},
        evaluated_at=datetime.now(timezone.utc),
    )


def test_nddpay_only_as_exception_and_vip_hypercare_strictly_protected() -> None:
    engine = TombamentoRuleEngine()
    out_nddpay = engine.evaluate(
        _make_input(status="Pendente preencher KYC - nddPay", tipos_emitidos={"CIOT COM MF"})
    )
    assert out_nddpay.verdict == RuleVerdict.MANUAL_REQUIRED
    assert out_nddpay.is_protected_from_auto_change is True
    assert out_nddpay.can_select_standard is False
    # Decisão do negócio (2026-12-03): nddPay pode ser tombado como exceção com motivo.
    assert out_nddpay.can_select_with_coordinator_auth is True

    out_vip = engine.evaluate(
        _make_input(status="Suporte Premium VIP", tipos_emitidos={"CIOT COM MF"})
    )
    assert out_vip.verdict == RuleVerdict.PROTECTED
    assert out_vip.is_protected_from_auto_change is True


def test_product_emission_rules_and_direct_handoff_without_hypercare() -> None:
    engine = TombamentoRuleEngine()

    # Pendente 1ª Emissão com emissão completa -> READY_FOR_HANDOFF direto (sem Em Hypercare)
    out_direct = engine.evaluate(
        _make_input(
            status="Pendente 1ª Emissão",
            product="CIOT + VPO",
            tipos_emitidos={"CIOT SEM MF", "Pedágio"},
        )
    )
    assert out_direct.verdict == RuleVerdict.READY_FOR_HANDOFF
    assert out_direct.rule_code == "READY_DIRECT_FROM_EMISSION"

    # CIOT/MF exige especificamente CIOT COM MF (CIOT SEM MF não basta)
    out_missing_mf = engine.evaluate(
        _make_input(
            status="Pendente tombar para suporte",
            product="CIOT/MF",
            tipos_emitidos={"CIOT SEM MF"},
        )
    )
    assert out_missing_mf.verdict == RuleVerdict.BLOCKED
    assert out_missing_mf.rule_code == "BLOCKED_INCONSISTENT_NO_EMISSION"


def test_tms_exclusion_filter_blocks_selected_tms_case_insensitively() -> None:
    engine = TombamentoRuleEngine()
    out_excluded = engine.evaluate(
        _make_input(
            status="Pendente tombar para suporte",
            product="CIOT",
            tipos_emitidos={"CIOT COM MF"},
            tms_name="Bsoft",
            excluded_tms=["BSOFT", "SSW"],
        )
    )
    assert out_excluded.verdict == RuleVerdict.BLOCKED
    assert out_excluded.rule_code == "EXCLUDED_BY_TMS_FILTER"
    assert out_excluded.is_tms_excluded is True
    assert out_excluded.can_select_standard is False

    # TMS não selecionado continua elegível para tombar normalmente
    out_allowed = engine.evaluate(
        _make_input(
            status="Pendente tombar para suporte",
            product="CIOT",
            tipos_emitidos={"CIOT COM MF"},
            tms_name="NDD",
            excluded_tms=["BSOFT", "SSW"],
        )
    )
    assert out_allowed.verdict == RuleVerdict.READY_FOR_HANDOFF
