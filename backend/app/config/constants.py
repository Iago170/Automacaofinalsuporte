"""Constantes de domínio, planilhas e limites operacionais (zero valores mágicos)."""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Planilha Implantações.xlsx (aba principal e de domínio)
# ---------------------------------------------------------------------------
IMPLANTACAO_DEFAULT_SHEET_NAME = "Controle Implantação"
IMPLANTACAO_LIST_SHEET_NAME = "list_oculto"
IMPLANTACAO_HEADER_ROW_NUMBER = 7  # skiprows=6 porque linhas 1-6 contêm legendas e fórmulas
IMPLANTACAO_LIST_HEADER_ROW_NUMBER = 2  # skiprows=1 na aba list_oculto

COL_PEDIDO_ALIASES: tuple[str, ...] = ("Pedido", "Nº Pedido", "Nº do Pedido", "ID Pedido")
COL_CLIENTE_ALIASES: tuple[str, ...] = ("Cliente",)
COL_CNPJ_ALIASES: tuple[str, ...] = ("CNPJ",)
COL_PARCEIRO_ALIASES: tuple[str, ...] = ("Parceiro",)
COL_STATUS_ALIASES: tuple[str, ...] = ("Status",)
COL_DATA_PEDIDO_ALIASES: tuple[str, ...] = ("Data Pedido",)
COL_PRODUTO_ALIASES: tuple[str, ...] = ("Produto",)
COL_TMS_ALIASES: tuple[str, ...] = ("TMS",)
COL_EXECUTIVO_ALIASES: tuple[str, ...] = ("Executivo",)
COL_TREINAMENTO_ALIASES: tuple[str, ...] = (" Treinamento", "Treinamento")
COL_GOLIVE_CIOT_ALIASES: tuple[str, ...] = ("Go live\nCIOT", "Go live CIOT")
COL_GOLIVE_VPO_ALIASES: tuple[str, ...] = ("Go live\nVPO", "Go live VPO")
COL_OBSERVACOES_ALIASES: tuple[str, ...] = ("Observações", "Observacoes")
COL_DATA_TOMBAMENTO_ALIASES: tuple[str, ...] = ("Data Tombamento",)
COL_RESPONSAVEL_ALIASES: tuple[str, ...] = ("Resposável", "Responsável")
COL_EMAIL_IGNORED = "Email"  # Coluna ignorada por regra: e-mail vem via API Salesforce

# ---------------------------------------------------------------------------
# Planilha Relatório Volumetria Clientes.csv
# ---------------------------------------------------------------------------
VOLUMETRIA_ENCODINGS: tuple[str, ...] = ("utf-16", "utf-16-le", "utf-16-be", "utf-8-sig", "utf-8")
VOLUMETRIA_SEPARATORS: tuple[str, ...] = ("\t", ";", ",")
VOLUMETRIA_REQUIRED_COLUMNS: frozenset[str] = frozenset({"CNPJ", "TipoOperacao", "Qtd"})

TIPO_OP_CIOT_COM_MF = "CIOT COM MF"
TIPO_OP_CIOT_SEM_MF = "CIOT SEM MF"
TIPO_OP_PEDAGIO = "Pedágio"

PRODUTO_CIOT = "CIOT"
PRODUTO_CIOT_MF = "CIOT/MF"
PRODUTO_VPO = "VPO"
PRODUTO_CIOT_VPO = "CIOT + VPO"
PRODUTO_CIOT_MF_VPO = "CIOT/MF + VPO"

PRODUCT_REQUIRED_EMISSIONS: dict[str, tuple[frozenset[str], ...]] = {
    PRODUTO_CIOT: (frozenset({TIPO_OP_CIOT_SEM_MF, TIPO_OP_CIOT_COM_MF}),),
    PRODUTO_CIOT_MF: (frozenset({TIPO_OP_CIOT_COM_MF}),),
    PRODUTO_VPO: (frozenset({TIPO_OP_PEDAGIO}),),
    PRODUTO_CIOT_VPO: (
        frozenset({TIPO_OP_CIOT_SEM_MF, TIPO_OP_CIOT_COM_MF}),
        frozenset({TIPO_OP_PEDAGIO}),
    ),
    PRODUTO_CIOT_MF_VPO: (
        frozenset({TIPO_OP_CIOT_COM_MF}),
        frozenset({TIPO_OP_PEDAGIO}),
    ),
}

# ---------------------------------------------------------------------------
# Status da planilha Controle Implantação (regras-negocio-tombamento)
# ---------------------------------------------------------------------------
STATUS_NDDPAY_MARKER = "- nddpay"
STATUS_EM_HYPERCARE = "Em Hypercare"
STATUS_SUPORTE_PREMIUM_VIP = "Suporte Premium VIP"
STATUS_FINALIZADA = "Implantação finalizada"
STATUS_PENDENTE_TOMBAR = "Pendente tombar para suporte"

STATUS_EMISSION_ELIGIBLE: frozenset[str] = frozenset({
    "Pendente 1ª Emissão",
    "Emissão Parcial - Pendente VPO",
    "Emissão Parcial - Pendente CIOT",
})

STATUS_IGNORED_QUEUE: frozenset[str] = frozenset({
    "Desistência",
    "Churn - Implantação",
    "Standby",
    "Pendencia Comercial",
    "Pendente Cadastro",
    "Pendente Integração",
    "Pendente Treinamento",
    "Aguardando Documentos",
    "Aguardando Preencher LP",
    "Revisando Documentos",
    "Aguardando abertura de conta",
    "Aguardando Raspagem de Conta",
    "Treinamento Gravado",
    "Sem retorno do cliente",
    "Pendente ajuste em banco",
})

STATUS_PROTECTED_EXACT: frozenset[str] = frozenset({
    STATUS_EM_HYPERCARE,
    STATUS_SUPORTE_PREMIUM_VIP,
})

# ---------------------------------------------------------------------------
# Resiliência, locks, segurança e limites
# ---------------------------------------------------------------------------
SYNC_ADVISORY_LOCK_KEY = 40928173
# Gravação em lote na planilha e retentativas não podem rodar ao mesmo tempo (mesmo arquivo).
SPREADSHEET_WRITEBACK_LOCK_KEY = 40928174
AUDIT_EVENT_SPREADSHEET_WRITEBACK_RUN = "SPREADSHEET_WRITEBACK_RUN"
# HH:MM válido (00:00–23:59) para as rotinas agendadas.
CRON_TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"
GRAPH_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({423, 429, 500, 502, 503, 504})
SALESFORCE_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})
WRITEBACK_MAX_ATTEMPTS_PER_CALL = 3
WRITEBACK_BASE_BACKOFF_SECONDS = 0.5
WRITEBACK_AUTO_RETRY_INTERVAL_MINUTES = 15
SOQL_BATCH_SIZE = 50
AUTH_RATE_LIMIT_MAX_ATTEMPTS = 20
AUTH_RATE_LIMIT_WINDOW_SECONDS = 60
DISPATCH_RATE_LIMIT_MAX_ATTEMPTS = 15
DISPATCH_RATE_LIMIT_WINDOW_SECONDS = 60
# Nome de quem tomba, digitado no modo TESTE (homologação) e gravado na auditoria do lote.
PERFORMED_BY_NAME_MAX_LENGTH = 120

# ---------------------------------------------------------------------------
# Identidade corporativa (Microsoft Entra ID)
# ---------------------------------------------------------------------------
# Usuários cadastrados por e-mail antes do 1º login recebem este oid provisório,
# que só pode ser substituído uma única vez pelo oid real da conta Microsoft.
PREPROVISIONED_OID_PREFIX = "preprovisioned:"
# Valor de exemplo do .env.example; produção exige um e-mail real (validado em settings).
PLACEHOLDER_INITIAL_ADMIN_EMAIL = "admin@suaempresa.com.br"
AUDIT_EVENT_PREPROVISIONED_USER_CLAIMED = "PREPROVISIONED_USER_CLAIMED"
AUDIT_EVENT_LOGIN_BLOCKED_IDENTITY_CONFLICT = "LOGIN_BLOCKED_IDENTITY_CONFLICT"

# Login OIDC: o state também vai num cookie do navegador que iniciou o login, para que
# um link de callback gerado por outra pessoa não logue a vítima na conta do atacante.
OIDC_STATE_COOKIE_NAME = "tombamento_oidc_state"
OIDC_STATE_COOKIE_PATH = "/api/auth/callback"
OIDC_STATE_TTL_MINUTES = 10

# ---------------------------------------------------------------------------
# Exportação CSV / write-back Excel
# ---------------------------------------------------------------------------
# Excel interpreta células iniciadas por estes caracteres como fórmula (CSV/Formula Injection).
SPREADSHEET_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")

DEFAULT_EMAIL_SUBJECT_TEMPLATE = "Finalização Implantação - {{cliente}}"
# Quebras de linha só deixam o modelo legível no editor; no HTML viram espaço.
DEFAULT_EMAIL_BODY_TEMPLATE = """<p>{{saudacao}},</p>
<p>Em caso de dúvidas, o atendimento será realizado por nossa equipe de suporte.</p>

<p><strong>Portais de apoio</strong></p>
<ol>
<li><strong>Portal de Suporte Integrado</strong><br>
Acesse: <a href="{{suporte_portal}}">Suporte Log - NDD</a><br>
Como acessar: Não é necessário criar novas senhas. Utilize as mesmas credenciais já utilizadas no sistema Ellevo.</li>
<li><strong>Central de Ajuda Interativa</strong><br>
Acesse: <a href="{{suporte_central_ajuda}}">{{suporte_central_ajuda}}</a><br>
Como funciona: Ambiente visual e intuitivo. Basta selecionar o produto utilizado no topo da página.<br>
<em>Dica para usuários do NDD Cargo: o acesso rápido também está disponível no banner inicial, do lado direito da tela.</em></li>
</ol>

<p><strong>Canais de contato</strong><br>
Telefone da central de suporte nddCargo: {{suporte_telefone}}<br>
E-mail: <a href="mailto:{{suporte_email}}">{{suporte_email}}</a></p>

<p><strong>Acesso ao sistema Ellevo</strong><br>
Caso não tenham recebido o usuário e senha de acesso em seu e-mail, solicitamos que seja enviado um e-mail diretamente para o suporte (<a href="mailto:{{suporte_email}}">{{suporte_email}}</a>) com as seguintes informações para criação do usuário:</p>
<ul>
<li>CNPJ da empresa;</li>
<li>Nome completo;</li>
<li>Número de telefone.</li>
</ul>

<p>Dúvidas, sigo à disposição.</p>
<p>Atenciosamente,</p>
"""
DEFAULT_SUPPORT_CONTACT_INFO: dict[str, str] = {
    "email": "suportelog@ndd.tech",
    "telefone": "+55 (49) 3251-8070 (opção 2)",
    "portal": "https://suportelog.ellevo.com/attendant/home",
    "central_ajuda": "https://helpcenter.ndd.tech",
}

# Padrões da primeira versão. Na subida da API, um campo que ainda esteja exatamente igual
# a estes valores (ninguém editou) é trocado pelo padrão atual; um campo editado fica intacto.
LEGACY_EMAIL_SUBJECT_TEMPLATE = "Bem-vindo ao Suporte — {{cliente}} (Pedido {{pedido}})"
LEGACY_EMAIL_BODY_TEMPLATE = (
    "<p>Olá, {{contato}}!</p>"
    "<p>A implantação da empresa <strong>{{cliente}}</strong> "
    "(CNPJ {{cnpj}}, Pedido <strong>{{pedido}}</strong>, Produto <strong>{{produto}}</strong>) "
    "foi concluída e seu atendimento já foi direcionado para a equipe de <strong>Suporte</strong>.</p>"
    "<p>Canais oficiais de atendimento:<br>"
    "E-mail: {{suporte_email}}<br>"
    "Telefone: {{suporte_telefone}}<br>"
    "Portal: {{suporte_portal}}<br>"
    "Horário: {{suporte_horario}}</p>"
    "<p>Atenciosamente,<br>Equipe de Implantação</p>"
)
LEGACY_SUPPORT_CONTACT_INFO: dict[str, str] = {
    "email": "suporte@empresa.com.br",
    "telefone": "(49) 0000-0000",
    "portal": "https://suporte.empresa.com.br",
    "horario": "Segunda a Sexta, 08:00 às 18:00",
}
AUDIT_EVENT_SETTINGS_DEFAULTS_UPGRADED = "SETTINGS_DEFAULTS_UPGRADED"
