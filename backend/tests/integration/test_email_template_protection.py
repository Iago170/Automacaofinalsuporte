"""Edição do e-mail ao cliente: perfil (API e banco), conteúdo recusado e envio protegido."""

from __future__ import annotations

from collections.abc import AsyncIterator
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import dependencies
from app.api.dependencies import SlidingWindowRateLimiter
from app.config.settings import Settings, get_settings
from app.domain.enums import UserRole
from app.domain.exceptions import ForbiddenError
from app.domain.schemas import SystemSettingsUpdate
from app.main import create_app
from app.repositories import settings_repository, user_repository
from app.repositories.database import get_db_session
from app.repositories.orm_models import Base
from app.services import settings_service
from app.services.email_renderer import render_client_handoff_email
from app.services.email_template_security import EmailTemplateValidationError

VALID_BODY = "<p>{{saudacao}}, {{contato}}!</p><p>Implantação do <strong>{{produto}}</strong> concluída.</p>"


@pytest.fixture()
async def api(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[httpx.AsyncClient, sessionmaker]]:
    # Limitador próprio: os vários logins daqui não podem consumir a cota de outros testes.
    monkeypatch.setattr(dependencies, "_rate_limiter", SlidingWindowRateLimiter())
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool, future=True
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db():
        with session_factory() as s:
            yield s

    app = create_app(settings=test_settings, init_db=False)
    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client, session_factory


async def _login(client: httpx.AsyncClient, role: str) -> dict[str, str]:
    res = await client.post(
        "/api/auth/dev-login", json={"email": f"{role.lower()}@empresa.com.br", "role": role}
    )
    assert res.status_code == 200
    return {"X-CSRF-Token": res.json()["csrf_token"]}


def _current_body(session_factory: sessionmaker) -> str:
    with session_factory() as s:
        return settings_repository.get_or_create_settings(s).email_body_template


# --- Perfil -----------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["OPERADOR", "VISUALIZADOR"])
async def test_only_admin_and_coordinator_can_edit_the_email(api, role: str) -> None:
    client, session_factory = api
    before = _current_body(session_factory)
    headers = await _login(client, role)

    res = await client.put("/api/settings", json={"email_body_template": VALID_BODY}, headers=headers)

    assert res.status_code == 403
    assert _current_body(session_factory) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["ADMIN", "COORDENADOR"])
async def test_admin_and_coordinator_save_a_valid_email(api, role: str) -> None:
    client, session_factory = api
    headers = await _login(client, role)

    res = await client.put("/api/settings", json={"email_body_template": VALID_BODY}, headers=headers)

    assert res.status_code == 200
    assert _current_body(session_factory) == VALID_BODY


# --- Conteúdo ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "patch",
    [
        {"email_body_template": "<p>Oi</p><script>fetch('/api/users')</script>"},
        {"email_body_template": '<a href="javascript:alert(document.cookie)">Clique</a>'},
        {"email_body_template": "<p>{{config.__class__}}</p>"},
        {"email_body_template": "<p>{% for x in range(9999999) %}x{% endfor %}</p>"},
        {"email_subject_template": "Oi\r\nBcc: vitima@x.example"},
        {"support_contact_info": {"portal": "javascript:alert(1)"}},
    ],
)
async def test_malicious_content_is_refused_and_nothing_is_saved(api, patch: dict) -> None:
    client, session_factory = api
    headers = await _login(client, "COORDENADOR")
    before = _current_body(session_factory)

    res = await client.put("/api/settings", json=patch, headers=headers)

    assert res.status_code == 422
    assert _current_body(session_factory) == before


@pytest.mark.asyncio
async def test_sql_injection_text_is_stored_as_plain_text(api) -> None:
    client, session_factory = api
    headers = await _login(client, "ADMIN")
    body = "<p>'; DROP TABLE users;--</p><p>1' OR '1'='1</p>"

    res = await client.put("/api/settings", json={"email_body_template": body}, headers=headers)

    assert res.status_code == 200
    assert _current_body(session_factory) == body
    with session_factory() as s:
        assert inspect(s.get_bind()).has_table("users")
        assert user_repository.get_user_by_email(s, "admin@empresa.com.br") is not None


# --- Banco ------------------------------------------------------------------------------


def _user(session: Session, email: str, role: UserRole, *, active: bool = True):
    return user_repository.create_or_update_user(session, email=email, name=email, role=role, active=active)


def test_database_refuses_template_change_by_operator(db_session: Session) -> None:
    row = settings_repository.get_or_create_settings(db_session)
    coordinator = _user(db_session, "coord@empresa.com.br", UserRole.COORDENADOR)
    operator = _user(db_session, "op@empresa.com.br", UserRole.OPERADOR)
    row.updated_by_user_id = coordinator.id
    db_session.commit()

    row.email_body_template = "<p>Texto trocado sem permissão</p>"
    row.updated_by_user_id = operator.id
    with pytest.raises(DBAPIError, match="ADMIN ou COORDENADOR"):
        db_session.commit()


def test_database_refuses_template_change_by_inactive_coordinator(db_session: Session) -> None:
    row = settings_repository.get_or_create_settings(db_session)
    inactive = _user(db_session, "ex-coord@empresa.com.br", UserRole.COORDENADOR, active=False)
    active = _user(db_session, "coord@empresa.com.br", UserRole.COORDENADOR)
    row.updated_by_user_id = active.id
    db_session.commit()

    row.support_contact_info = {**row.support_contact_info, "telefone": "(00) 0000-0000"}
    row.updated_by_user_id = inactive.id
    with pytest.raises(DBAPIError, match="ADMIN ou COORDENADOR"):
        db_session.commit()


def test_database_accepts_template_change_by_coordinator(db_session: Session) -> None:
    row = settings_repository.get_or_create_settings(db_session)
    coordinator = _user(db_session, "coord@empresa.com.br", UserRole.COORDENADOR)

    row.email_body_template = VALID_BODY
    row.updated_by_user_id = coordinator.id
    db_session.commit()

    assert settings_repository.get_or_create_settings(db_session).email_body_template == VALID_BODY


def test_database_still_allows_other_settings_changes(db_session: Session) -> None:
    row = settings_repository.get_or_create_settings(db_session)
    admin = _user(db_session, "admin@empresa.com.br", UserRole.ADMIN)
    row.updated_by_user_id = admin.id
    db_session.commit()

    row.max_batch_size = 42
    db_session.commit()

    assert settings_repository.get_or_create_settings(db_session).max_batch_size == 42


@pytest.mark.parametrize(
    ("column", "value"),
    [("email_subject_template", "x" * 251), ("email_subject_template", ""), ("email_body_template", "")],
)
def test_database_enforces_template_length(db_session: Session, column: str, value: str) -> None:
    row = settings_repository.get_or_create_settings(db_session)
    setattr(row, column, value)

    with pytest.raises(DBAPIError):
        db_session.commit()


# --- Envio ------------------------------------------------------------------------------


def _item(**overrides: object) -> SimpleNamespace:
    base = {
        "client_name": "Cliente",
        "salesforce_contact_name": "Contato",
        "salesforce_contact_email": "contato@cliente.example",
        "cnpj_normalized": "11222333000181",
        "order_number": "PED-1",
        "product": "CIOT",
        "tms_name": None,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _settings_row(**overrides: object) -> SimpleNamespace:
    base = {
        "email_subject_template": "Finalização - {{cliente}}",
        "email_body_template": '<p>{{cliente}}</p><a href="{{suporte_portal}}">Portal</a>',
        "support_contact_info": {"portal": "https://portal.example"},
        "environment_mode": "PRODUCTION",
        "test_recipient_email": "teste@empresa.example",
        "email_domain_allowlist": [],
        "email_domain_blocklist": [],
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def test_send_refuses_template_tampered_directly_in_database() -> None:
    row = _settings_row(email_body_template="<p>Oi</p><script>alert(1)</script>")

    with pytest.raises(EmailTemplateValidationError):
        render_client_handoff_email(_item(), row)


def test_client_data_is_never_expanded_as_a_variable() -> None:
    item = _item(client_name="{{suporte_portal}} <b>x</b>")

    rendered = render_client_handoff_email(item, _settings_row())

    assert "<p>{{suporte_portal}} &lt;b&gt;x&lt;/b&gt;</p>" in rendered.html_body


def test_unsafe_support_link_stored_in_database_is_dropped() -> None:
    row = _settings_row(support_contact_info={"portal": "javascript:alert(1)"})

    rendered = render_client_handoff_email(_item(), row)

    assert "javascript" not in rendered.html_body
    assert '<a href="">Portal</a>' in rendered.html_body


# --- Ataques pela API -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_template_cannot_be_changed_without_login(api) -> None:
    client, session_factory = api
    before = _current_body(session_factory)

    res = await client.put("/api/settings", json={"email_body_template": VALID_BODY})

    assert res.status_code == 401
    assert _current_body(session_factory) == before


@pytest.mark.asyncio
async def test_template_cannot_be_changed_without_csrf_token(api) -> None:
    client, session_factory = api
    await _login(client, "ADMIN")
    before = _current_body(session_factory)

    res = await client.put("/api/settings", json={"email_body_template": VALID_BODY})

    assert res.status_code == 403
    assert _current_body(session_factory) == before


@pytest.mark.asyncio
async def test_coordinator_demoted_after_login_loses_access_immediately(api) -> None:
    client, session_factory = api
    headers = await _login(client, "COORDENADOR")
    with session_factory() as s:
        user = user_repository.get_user_by_email(s, "coordenador@empresa.com.br")
        user.role = UserRole.OPERADOR.value
        s.commit()

    res = await client.put("/api/settings", json={"email_body_template": VALID_BODY}, headers=headers)

    assert res.status_code == 403


@pytest.mark.asyncio
async def test_hidden_fields_in_the_request_are_ignored(api) -> None:
    # Mass assignment: campos que não fazem parte do formulário não podem ser gravados.
    client, session_factory = api
    headers = await _login(client, "COORDENADOR")
    with session_factory() as s:
        row = settings_repository.get_or_create_settings(s)
        env_before = row.environment_mode

    res = await client.put(
        "/api/settings",
        json={
            "email_body_template": VALID_BODY,
            "environment_mode": "PRODUCTION" if env_before == "TEST" else "TEST",
            "updated_by_user_id": "00000000-0000-0000-0000-000000000000",
            "id": 999,
            "version": 1_000_000,
        },
        headers=headers,
    )

    assert res.status_code == 200
    with session_factory() as s:
        row = settings_repository.get_or_create_settings(s)
        assert row.environment_mode == env_before
        assert row.version < 1_000_000
        coordinator = user_repository.get_user_by_email(s, "coordenador@empresa.com.br")
        assert row.updated_by_user_id == coordinator.id


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "patch",
    [
        {"support_contact_info": {"email": {"$ne": None}}},
        {"support_contact_info": {"portal": ["javascript:alert(1)"]}},
        {"support_contact_info": {f"k{i}": "x" for i in range(11)}},
        {"email_body_template": {"__proto__": {"admin": True}}},
        {"email_body_template": "<p>" + "a" * 100_001 + "</p>"},
        {"email_subject_template": "x" * 1_001},
    ],
)
async def test_malformed_payload_types_and_oversized_values_are_rejected(api, patch: dict) -> None:
    client, session_factory = api
    headers = await _login(client, "ADMIN")
    before = _current_body(session_factory)

    res = await client.put("/api/settings", json=patch, headers=headers)

    assert res.status_code == 422
    assert _current_body(session_factory) == before


@pytest.mark.asyncio
async def test_rejected_template_leaves_other_fields_of_the_same_request_unsaved(api) -> None:
    client, session_factory = api
    headers = await _login(client, "ADMIN")
    with session_factory() as s:
        batch_before = settings_repository.get_or_create_settings(s).max_batch_size

    res = await client.put(
        "/api/settings",
        json={"max_batch_size": 7, "email_body_template": "<script>alert(1)</script>"},
        headers=headers,
    )

    assert res.status_code == 422
    with session_factory() as s:
        assert settings_repository.get_or_create_settings(s).max_batch_size == batch_before


@pytest.mark.parametrize("role", [UserRole.OPERADOR, UserRole.VISUALIZADOR])
def test_service_refuses_template_change_even_if_a_route_forgets_the_role_check(
    db_session: Session, role: UserRole
) -> None:
    actor = _user(db_session, "alguem@empresa.com.br", role)
    before = settings_repository.get_or_create_settings(db_session).email_body_template

    with pytest.raises(ForbiddenError):
        settings_service.update_settings(
            db_session,
            payload=SystemSettingsUpdate(email_body_template=VALID_BODY),
            actor=actor,
            ip_address=None,
        )

    assert settings_repository.get_or_create_settings(db_session).email_body_template == before


def test_service_still_lets_any_editor_role_change_non_email_settings(db_session: Session) -> None:
    # A trava é só do e-mail: o serviço não pode passar a recusar outras configurações.
    actor = _user(db_session, "coord@empresa.com.br", UserRole.COORDENADOR)

    settings_service.update_settings(
        db_session, payload=SystemSettingsUpdate(max_batch_size=33), actor=actor, ip_address=None
    )

    assert settings_repository.get_or_create_settings(db_session).max_batch_size == 33
