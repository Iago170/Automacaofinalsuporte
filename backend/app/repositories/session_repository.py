"""Repositório de sessões BFF e estados PKCE/OIDC."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.repositories.orm_models import OidcAuthStateModel, UserSessionModel


def save_oidc_state(
    session: Session,
    *,
    state: str,
    nonce: str,
    code_verifier: str,
    redirect_to: str,
    expires_at: datetime,
) -> OidcAuthStateModel:
    record = OidcAuthStateModel(
        state=state,
        nonce=nonce,
        code_verifier=code_verifier,
        redirect_to=redirect_to,
        expires_at=expires_at,
    )
    session.add(record)
    session.flush()
    return record


def pop_oidc_state(session: Session, state: str) -> OidcAuthStateModel | None:
    record = session.get(OidcAuthStateModel, state)
    if record is None:
        return None
    session.delete(record)
    session.flush()
    return record


def create_user_session(
    session: Session,
    *,
    user_id: UUID,
    token_hash: str,
    csrf_token: str,
    expires_at: datetime,
    ip_address: str | None,
    user_agent: str | None,
) -> UserSessionModel:
    record = UserSessionModel(
        user_id=user_id,
        token_hash=token_hash,
        csrf_token=csrf_token,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    session.add(record)
    session.flush()
    return record


def get_active_session_by_hash(session: Session, token_hash: str) -> UserSessionModel | None:
    now = datetime.now(timezone.utc)
    record = session.scalar(
        select(UserSessionModel).where(
            UserSessionModel.token_hash == token_hash,
            UserSessionModel.revoked_at.is_(None),
        )
    )
    if record is None:
        return None
    expires = record.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= now:
        return None
    return record


def revoke_session_by_hash(session: Session, token_hash: str) -> None:
    record = session.scalar(select(UserSessionModel).where(UserSessionModel.token_hash == token_hash))
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.now(timezone.utc)
        session.flush()


def purge_expired_oidc_states(session: Session) -> None:
    now = datetime.now(timezone.utc)
    session.execute(delete(OidcAuthStateModel).where(OidcAuthStateModel.expires_at < now))
