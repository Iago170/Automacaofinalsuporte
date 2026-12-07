"""Registro plugável de motores de regras."""

from __future__ import annotations

from app.rules.contract import RuleEngine
from app.rules.tombamento_engine import TombamentoRuleEngine

_ENGINES: dict[str, type[TombamentoRuleEngine]] = {
    "tombamento_v1_skill": TombamentoRuleEngine,
}


def get_rule_engine(name: str = "tombamento_v1_skill") -> RuleEngine:
    """Instancia o motor de regras configurado pelo nome."""
    engine_cls = _ENGINES.get(name)
    if engine_cls is None:
        raise ValueError(f"Motor de regras desconhecido: '{name}'.")
    return engine_cls()
