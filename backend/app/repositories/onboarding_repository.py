"""Repositório dos itens normalizados da fila de tombamento."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.domain.enums import OperationalStatus
from app.domain.schemas import OnboardingSummaryCounts
from app.repositories.orm_models import OnboardingItemModel


def get_item_by_id(session: Session, item_id: UUID) -> OnboardingItemModel | None:
    return session.get(OnboardingItemModel, item_id)


def get_items_by_ids(session: Session, item_ids: list[UUID]) -> list[OnboardingItemModel]:
    """Itens na ordem pedida: o lote é enviado na ordem em que foi montado, sempre igual."""
    if not item_ids:
        return []
    found = session.scalars(select(OnboardingItemModel).where(OnboardingItemModel.id.in_(item_ids))).all()
    position = {item_id: idx for idx, item_id in enumerate(item_ids)}
    return sorted(found, key=lambda item: position[item.id])


def get_by_composite_key(
    session: Session, *, cnpj_normalized: str, order_number: str, product: str
) -> OnboardingItemModel | None:
    return session.scalar(
        select(OnboardingItemModel).where(
            OnboardingItemModel.cnpj_normalized == cnpj_normalized,
            OnboardingItemModel.order_number == order_number,
            OnboardingItemModel.product == product,
        )
    )


def list_all_items(session: Session) -> list[OnboardingItemModel]:
    return list(session.scalars(select(OnboardingItemModel)).all())


def list_items_filtered(
    session: Session,
    *,
    status_filter: str | None = None,
    search: str | None = None,
    today: date | None = None,
    include_deferred_today: bool = False,
) -> list[OnboardingItemModel]:
    stmt = select(OnboardingItemModel)

    if status_filter and status_filter != "ALL":
        if status_filter == "OPEN_ALL":
            stmt = stmt.where(
                OnboardingItemModel.operational_status.in_([
                    OperationalStatus.READY_FOR_HANDOFF.value,
                    OperationalStatus.STANDBY.value,
                    OperationalStatus.MANUAL_REQUIRED.value,
                    OperationalStatus.BLOCKED.value,
                    OperationalStatus.PROTECTED.value,
                    OperationalStatus.SKIPPED.value,
                ])
            )
        else:
            stmt = stmt.where(OnboardingItemModel.operational_status == status_filter)

    if today is not None and not include_deferred_today:
        stmt = stmt.where(
            or_(
                OnboardingItemModel.deferred_for_date.is_(None),
                OnboardingItemModel.deferred_for_date != today,
            )
        )

    if search and search.strip():
        term = f"%{search.strip()}%"
        digits_only = "".join(ch for ch in search if ch.isdigit())
        conditions = [
            OnboardingItemModel.client_name.ilike(term),
            OnboardingItemModel.order_number.ilike(term),
            OnboardingItemModel.tms_name.ilike(term),
            OnboardingItemModel.partner_name.ilike(term),
            OnboardingItemModel.spreadsheet_status.ilike(term),
            OnboardingItemModel.cnpj_normalized.ilike(term),
        ]
        if digits_only:
            conditions.append(OnboardingItemModel.cnpj_normalized.ilike(f"%{digits_only}%"))
        stmt = stmt.where(or_(*conditions))

    stmt = stmt.order_by(
        OnboardingItemModel.eligible_since.asc().nullslast(),
        OnboardingItemModel.client_name.asc(),
    )
    return list(session.scalars(stmt).all())


def get_summary_counts(session: Session, *, today: date) -> OnboardingSummaryCounts:
    rows = session.execute(
        select(OnboardingItemModel.operational_status, func.count(OnboardingItemModel.id)).group_by(
            OnboardingItemModel.operational_status
        )
    ).all()
    counts_map = {status: count for status, count in rows}
    deferred_today = (
        session.scalar(
            select(func.count(OnboardingItemModel.id)).where(
                OnboardingItemModel.deferred_for_date == today
            )
        )
        or 0
    )
    ready_not_deferred = (
        session.scalar(
            select(func.count(OnboardingItemModel.id)).where(
                OnboardingItemModel.operational_status == OperationalStatus.READY_FOR_HANDOFF.value,
                or_(
                    OnboardingItemModel.deferred_for_date.is_(None),
                    OnboardingItemModel.deferred_for_date != today,
                ),
            )
        )
        or 0
    )
    return OnboardingSummaryCounts(
        ready_for_handoff=ready_not_deferred,
        standby=counts_map.get(OperationalStatus.STANDBY.value, 0),
        manual_required=counts_map.get(OperationalStatus.MANUAL_REQUIRED.value, 0),
        blocked=counts_map.get(OperationalStatus.BLOCKED.value, 0),
        protected=counts_map.get(OperationalStatus.PROTECTED.value, 0),
        finalized=counts_map.get(OperationalStatus.FINALIZED.value, 0),
        dispatched=counts_map.get(OperationalStatus.DISPATCHED.value, 0),
        skipped=counts_map.get(OperationalStatus.SKIPPED.value, 0),
        deferred_today=deferred_today,
        total=sum(counts_map.values()),
    )
