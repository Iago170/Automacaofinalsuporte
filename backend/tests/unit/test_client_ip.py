"""Garante que o IP usado em rate limit e auditoria não pode ser forjado pelo cliente."""

from __future__ import annotations

from starlette.requests import Request

from app.api.dependencies import get_client_ip

SOCKET_IP = "203.0.113.7"
SPOOFED_IP = "198.51.100.99"


def _build_request(headers: dict[str, str]) -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/auth/dev-login",
        "headers": [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in headers.items()],
        "client": (SOCKET_IP, 51000),
    }
    return Request(scope)


def test_client_ip_ignores_spoofed_x_forwarded_for() -> None:
    request = _build_request({"X-Forwarded-For": f"{SPOOFED_IP}, 10.0.0.1"})

    assert get_client_ip(request) == SOCKET_IP


def test_client_ip_uses_socket_address_without_proxy_header() -> None:
    assert get_client_ip(_build_request({})) == SOCKET_IP
