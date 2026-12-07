"""Cliente OIDC / OAuth2 Authorization Code + PKCE para Microsoft Entra ID."""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
import jwt
from jwt import PyJWKClient

from app.config.settings import Settings
from app.domain.exceptions import IntegrationError, UnauthorizedError


@dataclass(slots=True)
class EntraUserClaims:
    oid: str
    email: str
    name: str
    tid: str


def generate_pkce_pair() -> tuple[str, str]:
    """Gera (code_verifier, code_challenge S256) para fluxo PKCE seguro."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


class EntraOidcClient:
    """Autenticação corporativa Microsoft Entra ID com validação rigorosa de JWT/JWKS."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._base_auth = f"https://login.microsoftonline.com/{settings.entra_tenant_id}/oauth2/v2.0"
        self._jwks_url = f"https://login.microsoftonline.com/{settings.entra_tenant_id}/discovery/v2.0/keys"
        self._jwk_client = PyJWKClient(self._jwks_url)

    def build_authorize_url(self, *, state: str, nonce: str, code_challenge: str) -> str:
        params = {
            "client_id": self._settings.entra_client_id,
            "response_type": "code",
            "redirect_uri": self._settings.entra_redirect_uri,
            "response_mode": "query",
            "scope": "openid profile email User.Read",
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{self._base_auth}/authorize?{urlencode(params)}"

    def exchange_code_and_validate(
        self, *, code: str, code_verifier: str, expected_nonce: str
    ) -> EntraUserClaims:
        """Troca authorization code por id_token no backend e valida assinatura JWKS."""
        payload = {
            "client_id": self._settings.entra_client_id,
            "client_secret": self._settings.entra_client_secret,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self._settings.entra_redirect_uri,
            "code_verifier": code_verifier,
        }
        try:
            with httpx.Client(timeout=self._settings.http_timeout_seconds) as client:
                resp = client.post(f"{self._base_auth}/token", data=payload)
        except httpx.HTTPError as exc:
            raise IntegrationError(
                f"Falha ao contatar Microsoft Entra ID para troca de token: {exc}",
                service="entra_id",
            ) from exc

        if resp.status_code >= 400:
            raise UnauthorizedError("Autenticação Microsoft rejeitada ao validar código OAuth.")

        token_data = resp.json()
        id_token = token_data.get("id_token")
        if not id_token:
            raise UnauthorizedError("Resposta do Entra ID não retornou id_token.")

        return self.validate_id_token(id_token=id_token, expected_nonce=expected_nonce)

    def validate_id_token(self, *, id_token: str, expected_nonce: str) -> EntraUserClaims:
        """Valida assinatura JWKS, iss, aud, exp, nonce e tenant ID corporativo."""
        expected_issuer = f"https://login.microsoftonline.com/{self._settings.entra_tenant_id}/v2.0"
        try:
            signing_key = self._jwk_client.get_signing_key_from_jwt(id_token)
            decoded = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self._settings.entra_client_id,
                issuer=expected_issuer,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise UnauthorizedError(f"Token Microsoft Entra ID inválido: {exc}") from exc

        if decoded.get("tid") != self._settings.entra_tenant_id:
            raise UnauthorizedError("Tenant Microsoft não autorizado para este sistema.")
        if decoded.get("nonce") != expected_nonce:
            raise UnauthorizedError("Nonce OIDC inválido.")

        oid = str(decoded.get("oid") or decoded.get("sub") or "").strip()
        email = str(
            decoded.get("preferred_username") or decoded.get("email") or decoded.get("upn") or ""
        ).strip().lower()
        name = str(decoded.get("name") or email).strip()
        if not oid or not email:
            raise UnauthorizedError("Token Entra ID sem oid ou e-mail corporativo.")

        return EntraUserClaims(oid=oid, email=email, name=name, tid=str(decoded["tid"]))
