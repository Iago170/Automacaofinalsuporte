"""Serviço de autenticação BFF (Microsoft Entra ID + sessões opacas no PostgreSQL)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config.constants import OIDC_STATE_TTL_MINUTES
from app.config.settings import Settings
from app.domain.enums import UserRole
from app.domain.exceptions import ForbiddenError, UnauthorizedError
from app.integrations.entra_oidc_client import EntraOidcClient, generate_pkce_pair
from app.repositories import audit_repository, session_repository, user_repository
from app.repositories.orm_models import UserModel, UserSessionModel
from app.services import entra_identity_service


def hash_session_token(raw_token: str, secret_key: str) -> str:
    return hashlib.sha256(f"{secret_key}:{raw_token}".encode("utf-8")).hexdigest()


def start_entra_login(session: Session, settings: Settings, redirect_to: str = "/") -> tuple[str, str]:
    """Inicia fluxo OIDC + PKCE salvando state e nonce no PostgreSQL.

    Retorna (authorize_url, state); a rota grava o state em cookie do navegador.
    """
    session_repository.purge_expired_oidc_states(session)
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    code_verifier, code_challenge = generate_pkce_pair()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=OIDC_STATE_TTL_MINUTES)

    safe_redirect = redirect_to if redirect_to.startswith("/") and not redirect_to.startswith("//") else "/"
    session_repository.save_oidc_state(
        session,
        state=state,
        nonce=nonce,
        code_verifier=code_verifier,
        redirect_to=safe_redirect,
        expires_at=expires_at,
    )
    session.commit()

    oidc_client = EntraOidcClient(settings)
    authorize_url = oidc_client.build_authorize_url(state=state, nonce=nonce, code_challenge=code_challenge)
    return authorize_url, state


def complete_entra_callback(
    session: Session,
    settings: Settings,
    *,
    code: str,
    state: str,
    browser_state: str | None,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[UserModel, str, str, str]:
    """Finaliza callback OIDC, valida JWT/usuário ativo e cria sessão BFF."""
    # Login CSRF: o state precisa ter sido emitido para ESTE navegador. Sem essa checagem,
    # um link de callback com code/state do atacante logaria a vítima na conta dele.
    if not browser_state or not hmac.compare_digest(browser_state, state):
        raise UnauthorizedError("Login não iniciado neste navegador. Clique em entrar novamente.")

    state_row = session_repository.pop_oidc_state(session, state)
    if state_row is None:
        session.commit()
        raise UnauthorizedError("Estado OAuth inválido ou expirado.")

    exp = state_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        session.commit()
        raise UnauthorizedError("Sessão de login Microsoft expirada. Tente novamente.")

    oidc_client = EntraOidcClient(settings)
    claims = oidc_client.exchange_code_and_validate(
        code=code,
        code_verifier=state_row.code_verifier,
        expected_nonce=state_row.nonce,
    )

    user = entra_identity_service.resolve_entra_user(
        session,
        claims=claims,
        initial_admin_email=settings.initial_admin_email,
        ip_address=ip_address,
    )
    if not user.active:
        audit_repository.append_audit_log(
            session,
            event_type="LOGIN_BLOCKED_INACTIVE",
            actor_user_id=user.id,
            actor_oid=user.microsoft_oid,
            actor_name=user.name,
            actor_email=user.email,
            ip_address=ip_address,
            payload={"reason": "user_inactive"},
        )
        session.commit()
        raise ForbiddenError("Usuário corporativo está inativo no sistema.")

    raw_token, csrf_token = _create_session_for_user(
        session, settings, user, ip_address=ip_address, user_agent=user_agent, method="entra_oidc"
    )
    return user, raw_token, csrf_token, state_row.redirect_to


def login_dev_local(
    session: Session,
    settings: Settings,
    *,
    email: str,
    name: str | None,
    role: UserRole,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[UserModel, str, str]:
    """Login local permitido somente com APP_ENV=development e flag explícita."""
    if not settings.dev_login_available:
        raise ForbiddenError("Login de desenvolvimento desabilitado neste ambiente.")

    user = _get_or_create_dev_user(session, email=email, name=name, role=role)
    user.last_login_at = datetime.now(timezone.utc)
    raw_token, csrf_token = _create_session_for_user(
        session, settings, user, ip_address=ip_address, user_agent=user_agent, method="dev_local"
    )
    return user, raw_token, csrf_token


def _get_or_create_dev_user(
    session: Session, *, email: str, name: str | None, role: UserRole
) -> UserModel:
    """O papel escolhido só vale para usuário novo.

    Antes, o dev-login sobrescrevia papel e reativava qualquer usuário existente pelo
    e-mail (ex.: rebaixar o ADMIN real ou reativar alguém desligado).
    """
    clean_email = email.strip().lower()
    existing = user_repository.get_user_by_email(session, clean_email)
    if existing is not None:
        if not existing.active:
            raise ForbiddenError("Usuário inativo no sistema.")
        return existing
    return user_repository.create_or_update_user(
        session,
        email=clean_email,
        name=(name or clean_email.split("@")[0]).strip(),
        role=role,
        active=True,
    )


def _create_session_for_user(
    session: Session,
    settings: Settings,
    user: UserModel,
    *,
    ip_address: str | None,
    user_agent: str | None,
    method: str,
) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(48)
    csrf_token = secrets.token_urlsafe(32)
    token_hash = hash_session_token(raw_token, settings.session_secret_key)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours)

    session_repository.create_user_session(
        session,
        user_id=user.id,
        token_hash=token_hash,
        csrf_token=csrf_token,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    audit_repository.append_audit_log(
        session,
        event_type="LOGIN_SUCCESS",
        actor_user_id=user.id,
        actor_oid=user.microsoft_oid,
        actor_name=user.name,
        actor_email=user.email,
        ip_address=ip_address,
        entity_type="user",
        entity_id=str(user.id),
        payload={"method": method, "role": user.role},
    )
    session.commit()
    return raw_token, csrf_token


def resolve_session_user(
    session: Session, settings: Settings, raw_token: str | None
) -> tuple[UserModel, UserSessionModel] | None:
    if not raw_token:
        return None
    token_hash = hash_session_token(raw_token, settings.session_secret_key)
    sess = session_repository.get_active_session_by_hash(session, token_hash)
    if sess is None:
        return None
    user = user_repository.get_user_by_id(session, sess.user_id)
    if user is None or not user.active:
        return None
    return user, sess


def logout_session(
    session: Session, settings: Settings, raw_token: str | None, ip_address: str | None
) -> None:
    if not raw_token:
        return
    token_hash = hash_session_token(raw_token, settings.session_secret_key)
    sess = session_repository.get_active_session_by_hash(session, token_hash)
    session_repository.revoke_session_by_hash(session, token_hash)
    if sess is not None:
        user = user_repository.get_user_by_id(session, sess.user_id)
        audit_repository.append_audit_log(
            session,
            event_type="LOGOUT",
            actor_user_id=sess.user_id,
            actor_oid=user.microsoft_oid if user else None,
            actor_name=user.name if user else None,
            actor_email=user.email if user else None,
            ip_address=ip_address,
        )
    session.commit()
