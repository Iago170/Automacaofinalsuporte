"""Validação do modelo de e-mail (assunto, corpo HTML e canais do suporte).

Por quê: o corpo é HTML editado na tela de Configurações e vai para todos os clientes
tombados. Sem filtro, um <script>, um atributo onclick ou um link "javascript:" sairia
para a caixa de entrada dos clientes. O modelo também nunca é executado: as variáveis são
trocadas por texto fixo, não há motor de template (Jinja, eval). Sintaxes de motor de
template são recusadas mesmo assim, para que nenhuma tentativa chegue ao banco.

Injeção de SQL não depende deste módulo: toda gravação passa pelo SQLAlchemy com parâmetros,
então um texto como "'; DROP TABLE users;--" é gravado e enviado como texto comum.

O HTML é reconstruído do zero (parse → só as tags e atributos permitidos → texto escapado):
qualquer coisa que o filtro não reconheça vira texto inerte, nunca HTML.
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import Final

from app.domain.exceptions import EmailValidationError
from app.services.email_security import sanitize_and_validate_email

SUBJECT_MAX_LENGTH: Final = 250
BODY_MAX_LENGTH: Final = 50_000
SUPPORT_TEXT_MAX_LENGTH: Final = 120
SUPPORT_URL_MAX_LENGTH: Final = 500

# Variáveis que o renderizador substitui. Qualquer outra {{...}} é recusada.
TEMPLATE_VARIABLES: Final[frozenset[str]] = frozenset({
    "saudacao",
    "cliente",
    "contato",
    "cnpj",
    "pedido",
    "produto",
    "tms",
    "suporte_email",
    "suporte_telefone",
    "suporte_portal",
    "suporte_central_ajuda",
    "suporte_horario",
})
# Variáveis cujo valor é um link (validado ao salvar os canais): podem ser o href inteiro.
URL_VARIABLES: Final[frozenset[str]] = frozenset({"suporte_portal", "suporte_central_ajuda"})

SUPPORT_CONTACT_KEYS: Final[frozenset[str]] = frozenset(
    {"email", "telefone", "portal", "central_ajuda", "horario"}
)

ALLOWED_TAGS: Final[frozenset[str]] = frozenset({
    "p", "br", "strong", "b", "em", "i", "u", "s",
    "ul", "ol", "li", "a", "h2", "h3", "blockquote", "hr",
})
VOID_TAGS: Final[frozenset[str]] = frozenset({"br", "hr"})
ALLOWED_ATTRIBUTES: Final[dict[str, frozenset[str]]] = {
    "a": frozenset({"href", "target", "rel"}),
    "ol": frozenset({"start"}),
}
ALLOWED_REL_TOKENS: Final[frozenset[str]] = frozenset({"noopener", "noreferrer", "nofollow"})

_PLACEHOLDER_RE: Final = re.compile(r"\{\{([a-z_]+)\}\}")
# Sintaxes de motores de template (Jinja/Twig, ERB/JSP, JS/EL, Ruby). Nenhuma é usada aqui.
_TEMPLATE_ENGINE_MARKERS: Final = ("{{", "}}", "{%", "%}", "{#", "#}", "${", "#{", "<%", "%>")
# Controles invisíveis e caracteres bidi (spoofing do texto exibido ao cliente).
_FORBIDDEN_CHARS_RE: Final = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]"
)
_SAFE_URL_RE: Final = re.compile(r"^https?://[^\s\"'<>`\\]+$", re.IGNORECASE)
_SAFE_MAILTO_RE: Final = re.compile(r"^mailto:[^\s\"'<>`\\]+$", re.IGNORECASE)
_SAFE_TEL_RE: Final = re.compile(r"^tel:[0-9+()\-. ]+$", re.IGNORECASE)
_UNSAFE_TEXT_CHARS: Final = frozenset("<>\"'`{}\\")


class EmailTemplateValidationError(EmailValidationError):
    """422. Herda de EmailValidationError: no envio, vira falha registrada do item, não erro 500."""

    error_code = "EMAIL_TEMPLATE_INVALID"


# --- Variáveis e sintaxe de template ------------------------------------------------------


def _check_placeholders(text: str, field: str) -> None:
    unknown = sorted({name for name in _PLACEHOLDER_RE.findall(text) if name not in TEMPLATE_VARIABLES})
    if unknown:
        listed = ", ".join("{{" + name + "}}" for name in unknown)
        raise EmailTemplateValidationError(f"{field}: variável desconhecida {listed}.")

    leftover = _PLACEHOLDER_RE.sub("", text)
    for marker in _TEMPLATE_ENGINE_MARKERS:
        if marker in leftover:
            raise EmailTemplateValidationError(
                f"{field}: o trecho \"{marker}\" não é permitido. Use apenas as variáveis da lista, "
                "no formato {{nome}}."
            )


def _check_forbidden_chars(text: str, field: str) -> None:
    if _FORBIDDEN_CHARS_RE.search(text):
        raise EmailTemplateValidationError(f"{field}: contém caracteres de controle ou invisíveis.")


# --- Assunto --------------------------------------------------------------------------------


def validate_subject_template(raw: str) -> str:
    subject = raw.strip()
    if not subject:
        raise EmailTemplateValidationError("Informe o assunto do e-mail.")
    if len(subject) > SUBJECT_MAX_LENGTH:
        raise EmailTemplateValidationError(f"O assunto pode ter no máximo {SUBJECT_MAX_LENGTH} caracteres.")
    if "\r" in subject or "\n" in subject:
        raise EmailTemplateValidationError("O assunto não pode ter quebra de linha.")
    _check_forbidden_chars(subject, "Assunto")
    _check_placeholders(subject, "Assunto")
    return subject


# --- Corpo HTML -----------------------------------------------------------------------------


def is_safe_href(value: str) -> bool:
    """Link final (já com valores): só http(s), mailto e tel, sem espaço nem aspas."""
    candidate = value.strip()
    return bool(
        _SAFE_URL_RE.match(candidate) or _SAFE_MAILTO_RE.match(candidate) or _SAFE_TEL_RE.match(candidate)
    )


def _is_safe_href_template(value: str) -> bool:
    candidate = value.strip()
    if candidate in {"{{" + name + "}}" for name in URL_VARIABLES}:
        return True
    # Esquema fixo no modelo: valores de variáveis só entram depois dele, escapados.
    return is_safe_href(_PLACEHOLDER_RE.sub("x", candidate))


class _AllowlistHtmlRebuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.violations: list[str] = []

    def _violation(self, message: str) -> None:
        if message not in self.violations:
            self.violations.append(message)

    def _emit_start(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in ALLOWED_TAGS:
            self._violation(f"a tag <{tag}> não é permitida")
            return
        allowed = ALLOWED_ATTRIBUTES.get(tag, frozenset())
        rendered: list[str] = []
        for name, value in attrs:
            value = value or ""
            if name not in allowed:
                self._violation(f"o atributo \"{name}\" em <{tag}> não é permitido")
                continue
            if name == "href" and not _is_safe_href_template(value):
                self._violation("links só podem usar http://, https://, mailto: ou tel:")
                continue
            if name == "target" and value != "_blank":
                self._violation("o único destino de link permitido é _blank")
                continue
            if name == "rel":
                tokens = value.split()
                if not tokens or any(t.lower() not in ALLOWED_REL_TOKENS for t in tokens):
                    self._violation("rel do link só aceita noopener, noreferrer e nofollow")
                    continue
            if name == "start" and not value.isdigit():
                self._violation("o início da lista numerada deve ser um número")
                continue
            rendered.append(f' {name}="{html.escape(value.strip(), quote=True)}"')
        self.parts.append(f"<{tag}{''.join(rendered)}>")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._emit_start(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._emit_start(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag not in ALLOWED_TAGS:
            self._violation(f"a tag <{tag}> não é permitida")
            return
        if tag not in VOID_TAGS:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        self.parts.append(html.escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        self._violation("comentários HTML (<!-- -->) não são permitidos")

    def handle_decl(self, decl: str) -> None:
        self._violation("declarações (<!...>) não são permitidas")

    def unknown_decl(self, data: str) -> None:
        self._violation("blocos <![...]> não são permitidos")

    def handle_pi(self, data: str) -> None:
        self._violation("instruções <?...?> não são permitidas")


def sanitize_body_template(raw: str) -> str:
    """Valida e devolve o corpo reconstruído só com o HTML permitido. Recusa (422) o resto."""
    body = raw.strip()
    if not body:
        raise EmailTemplateValidationError("O corpo do e-mail não pode ficar vazio.")
    if len(body) > BODY_MAX_LENGTH:
        raise EmailTemplateValidationError(
            f"O corpo do e-mail pode ter no máximo {BODY_MAX_LENGTH:,} caracteres.".replace(",", ".")
        )
    _check_forbidden_chars(body, "Corpo do e-mail")
    _check_placeholders(body, "Corpo do e-mail")

    rebuilder = _AllowlistHtmlRebuilder()
    rebuilder.feed(body)
    # Tag aberta e não fechada no fim ("<a href=..."): o parser a descartaria em silêncio,
    # junto com o texto depois dela.
    if rebuilder.rawdata.lstrip().startswith("<"):
        rebuilder.violations.append("há uma tag HTML incompleta (falta fechar com >)")
    rebuilder.close()
    if rebuilder.violations:
        raise EmailTemplateValidationError(
            "Corpo do e-mail recusado: " + "; ".join(rebuilder.violations) + "."
        )
    return "".join(rebuilder.parts)


# --- Canais do suporte ----------------------------------------------------------------------


def validate_support_contact_info(raw: dict[str, str]) -> dict[str, str]:
    unknown = sorted(set(raw) - SUPPORT_CONTACT_KEYS)
    if unknown:
        raise EmailTemplateValidationError(f"Canal de suporte desconhecido: {', '.join(unknown)}.")

    cleaned: dict[str, str] = {}
    for key, value in raw.items():
        value = (value or "").strip()
        label = key.replace("_", " ")
        _check_forbidden_chars(value, f"Suporte ({label})")
        if not value:
            cleaned[key] = ""
        elif key == "email":
            cleaned[key] = sanitize_and_validate_email(value)
        elif key in {"portal", "central_ajuda"}:
            if len(value) > SUPPORT_URL_MAX_LENGTH or not _SAFE_URL_RE.match(value):
                raise EmailTemplateValidationError(
                    f"Suporte ({label}): informe um link completo começando com https:// ou http://."
                )
            cleaned[key] = value
        else:
            if len(value) > SUPPORT_TEXT_MAX_LENGTH or any(c in _UNSAFE_TEXT_CHARS for c in value):
                raise EmailTemplateValidationError(
                    f"Suporte ({label}): até {SUPPORT_TEXT_MAX_LENGTH} caracteres, sem < > \" ' ` {{ }} \\."
                )
            cleaned[key] = value
    return cleaned
