"""Repositório da fila dedicada de falhas parciais de write-back."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import WritebackFailureState
from app.repositories.orm_models import WritebackFailureModel


def get_failure_by_id(session: Session, failure_id: UUID) -> WritebackFailureModel | None:
    return session.get(WritebackFailureModel, failure_id)


def get_failures_by_ids(session: Session, failure_ids: list[UUID]) -> list[WritebackFailureModel]:
    if not failure_ids:
        return []
    return list(
        session.scalars(
            select(WritebackFailureModel).where(WritebackFailureModel.id.in_(failure_ids))
        ).all()
    )


def list_failures(session: Session, *, status: str | None = None) -> list[WritebackFailureModel]:
    stmt = select(WritebackFailureModel)
    if status:
        stmt = stmt.where(WritebackFailureModel.status == status)
    stmt = stmt.order_by(WritebackFailureModel.created_at.desc())
    return list(session.scalars(stmt).all())


def list_open_failures_due_for_retry(session: Session) -> list[WritebackFailureModel]:
    return list(
        session.scalars(
            select(WritebackFailureModel)
            .where(WritebackFailureModel.status == WritebackFailureState.OPEN.value)
            .order_by(WritebackFailureModel.created_at.asc())
        ).all()
    )
