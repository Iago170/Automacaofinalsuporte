"""Repositório do cadastro e filtro de exclusão de TMS."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import OperationalStatus
from app.repositories.orm_models import OnboardingItemModel, TmsRegistryModel


def list_tms_entries(session: Session) -> list[TmsRegistryModel]:
    return list(session.scalars(select(TmsRegistryModel).order_by(TmsRegistryModel.name.asc())).all())


def get_excluded_tms_names(session: Session) -> list[str]:
    return list(
        session.scalars(
            select(TmsRegistryModel.name)
            .where(TmsRegistryModel.exclude_from_handoff.is_(True))
            .order_by(TmsRegistryModel.name.asc())
        ).all()
    )


def ensure_tms_names_registered(session: Session, tms_names: list[str]) -> None:
    """Registra automaticamente TMS descobertos nas planilhas sem sobrescrever exclusões existentes."""
    existing = {
        row.name.strip().upper(): row
        for row in session.scalars(select(TmsRegistryModel)).all()
    }
    for raw_name in tms_names:
        clean = raw_name.strip()
        if not clean:
            continue
        key = clean.upper()
        if key not in existing:
            mode = "MANUAL" if "(N_INT)" in key else "INTEGRATED"
            model = TmsRegistryModel(
                name=clean,
                integration_mode=mode,
                exclude_from_handoff=False,
                active=True,
            )
            session.add(model)
            existing[key] = model
    session.flush()


def set_excluded_tms_names(
    session: Session, *, excluded_names: list[str], actor_user_id: UUID | None
) -> list[str]:
    """Atualiza quais TMS estão marcados para NÃO serem tombados (case-insensitive)."""
    target_upper = {name.strip().upper() for name in excluded_names if name.strip()}
    entries = list_tms_entries(session)
    existing_upper = {entry.name.strip().upper() for entry in entries}

    for entry in entries:
        entry.exclude_from_handoff = entry.name.strip().upper() in target_upper
        entry.updated_by_user_id = actor_user_id

    for raw_name in excluded_names:
        clean = raw_name.strip()
        if clean and clean.upper() not in existing_upper:
            session.add(
                TmsRegistryModel(
                    name=clean,
                    integration_mode="INTEGRATED",
                    exclude_from_handoff=True,
                    active=True,
                    updated_by_user_id=actor_user_id,
                )
            )
            existing_upper.add(clean.upper())

    session.flush()
    return get_excluded_tms_names(session)


def count_items_by_tms(session: Session) -> dict[str, tuple[int, int]]:
    """Retorna {TMS_UPPER: (total_itens, itens_aptos_ou_bloqueados_por_tms)}."""
    rows = session.execute(
        select(
            OnboardingItemModel.tms_name,
            OnboardingItemModel.operational_status,
            OnboardingItemModel.applied_rule_code,
            func.count(OnboardingItemModel.id),
        )
        .where(OnboardingItemModel.tms_name.is_not(None))
        .group_by(
            OnboardingItemModel.tms_name,
            OnboardingItemModel.operational_status,
            OnboardingItemModel.applied_rule_code,
        )
    ).all()

    summary: dict[str, tuple[int, int]] = {}
    for tms_name, op_status, rule_code, count in rows:
        if not tms_name:
            continue
        key = tms_name.strip().upper()
        total_prev, handoff_prev = summary.get(key, (0, 0))
        is_handoff_candidate = (
            op_status == OperationalStatus.READY_FOR_HANDOFF.value
            or rule_code == "EXCLUDED_BY_TMS_FILTER"
        )
        summary[key] = (total_prev + count, handoff_prev + (count if is_handoff_candidate else 0))
    return summary
