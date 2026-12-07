"""Rotas de autenticação BFF (Microsoft Entra ID + sessão HttpOnly + modo local de dev)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.dependencies import (
    SESSION_COOKIE_NAME,
    get_client_ip,
    rate_limit_auth,
    verify_csrf,
)
from app.config.constants import (
    OIDC_STATE_COOKIE_NAME,
    OIDC_STATE_COOKIE_PATH,
    OIDC_STATE_TTL_MINUTES,
)
from app.config.settings import Settings, get_settings
from app.domain.enums import EnvironmentMode
from app.domain.schemas import AuthSessionInfo, DevLoginRequest, UserRead
from app.repositories import settings_repository
from app.repositories.database import get_db_session
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])


def _set_session_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


def _set_oidc_state_cookie(response: Response, state: str, settings: Settings) -> None:
    # SameSite=Lax: o retorno da Microsoft é navegação GET de topo, então o cookie é enviado.
    # Path restrito ao callback para não trafegar nas demais chamadas da API.
    response.set_cookie(
        key=OIDC_STATE_COOKIE_NAME,
        value=state,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=OIDC_STATE_TTL_MINUTES * 60,
        path=OIDC_STATE_COOKIE_PATH,
    )


@router.get("/login", dependencies=[Depends(rate_limit_auth)])
def entra_login(
    redirect_to: str = Query(default="/"),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    authorize_url, state = auth_service.start_entra_login(db, settings, redirect_to=redirect_to)
    response = RedirectResponse(url=authorize_url, status_code=302)
    _set_oidc_state_cookie(response, state, settings)
    return response


@router.get("/callback", dependencies=[Depends(rate_limit_auth)])
def entra_callback(
    request: Request,
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    _, raw_token, _, redirect_to = auth_service.complete_entra_callback(
        db,
        settings,
        code=code,
        state=state,
        browser_state=request.cookies.get(OIDC_STATE_COOKIE_NAME),
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    target = f"{settings.frontend_origin.rstrip('/')}{redirect_to}"
    response = RedirectResponse(url=target, status_code=302)
    _set_session_cookie(response, raw_token, settings)
    response.delete_cookie(key=OIDC_STATE_COOKIE_NAME, path=OIDC_STATE_COOKIE_PATH)
    return response


@router.post("/dev-login", response_model=AuthSessionInfo, dependencies=[Depends(rate_limit_auth)])
def dev_local_login(
    payload: DevLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> AuthSessionInfo:
    user, raw_token, csrf_token = auth_service.login_dev_local(
        db,
        settings,
        email=payload.email,
        name=payload.name,
        role=payload.role,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_session_cookie(response, raw_token, settings)
    cfg = settings_repository.get_or_create_settings(db)
    db.commit()
    return AuthSessionInfo(
        authenticated=True,
        user=UserRead.model_validate(user),
        csrf_token=csrf_token,
        environment_mode=EnvironmentMode(cfg.environment_mode),
        salesforce_mode=settings.salesforce_mode,
        dev_local_auth_enabled=settings.dev_login_available,
    )


@router.get("/me", response_model=AuthSessionInfo)
def get_current_session(
    request: Request,
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> AuthSessionInfo:
    cfg = settings_repository.get_or_create_settings(db)
    db.commit()
    resolved = auth_service.resolve_session_user(db, settings, request.cookies.get(SESSION_COOKIE_NAME))
    if resolved is None:
        return AuthSessionInfo(
            authenticated=False,
            environment_mode=EnvironmentMode(cfg.environment_mode),
            salesforce_mode=settings.salesforce_mode,
            dev_local_auth_enabled=settings.dev_login_available,
        )
    user, sess = resolved
    return AuthSessionInfo(
        authenticated=True,
        user=UserRead.model_validate(user),
        csrf_token=sess.csrf_token,
        environment_mode=EnvironmentMode(cfg.environment_mode),
        salesforce_mode=settings.salesforce_mode,
        dev_local_auth_enabled=settings.dev_login_available,
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    _auth=Depends(verify_csrf),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, bool]:
    auth_service.logout_session(
        db, settings, request.cookies.get(SESSION_COOKIE_NAME), get_client_ip(request)
    )
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"ok": True}
