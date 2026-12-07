"""Repositório append-only da trilha de auditoria."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.repositories.orm_models import AuditLogModel


def append_audit_log(
    session: Session,
    *,
    event_type: str,
    actor_user_id: UUID | None = None,
    actor_oid: str | None = None,
    actor_name: str | None = None,
    actor_email: str | None = None,
    ip_address: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> AuditLogModel:
    """Insere novo evento imutável na tabela audit_logs."""
    entry = AuditLogModel(
        event_type=event_type,
        actor_user_id=actor_user_id,
        actor_oid=actor_oid,
        actor_name=actor_name,
        actor_email=actor_email,
        ip_address=ip_address,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=payload or {},
    )
    session.add(entry)
    session.flush()
    return entry


def list_audit_logs(
    session: Session,
    *,
    event_type: str | None = None,
    actor_email: str | None = None,
    limit: int = 200,
) -> list[AuditLogModel]:
    stmt = select(AuditLogModel)
    if event_type:
        stmt = stmt.where(AuditLogModel.event_type == event_type)
    if actor_email:
        stmt = stmt.where(AuditLogModel.actor_email.ilike(f"%{actor_email.strip()}%"))
    stmt = stmt.order_by(AuditLogModel.created_at.desc()).limit(limit)
    return list(session.scalars(stmt).all())
