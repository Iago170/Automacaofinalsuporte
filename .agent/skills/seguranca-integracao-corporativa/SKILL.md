---
name: seguranca-integracao-corporativa
description: Garante arquitetura segura desde o início ao desenvolver ou revisar sistemas internos que integram Microsoft Graph, Salesforce, PostgreSQL e disparo automático de e-mails. Ative sempre que o usuário pedir código, arquitetura, endpoints, queries ou revisão de segurança para integrações com Microsoft Entra ID (SSO/RBAC), Salesforce API, banco PostgreSQL ou automação de envio de e-mails corporativos.
---

# Seguranca Integracao Corporativa

Diretrizes obrigatórias de segurança para construção e revisão de sistemas internos que conectam Microsoft Graph, Salesforce, PostgreSQL e disparo automatizado de e-mails.

## Quando Usar

- Ao projetar a arquitetura inicial ou estruturar pastas e configurações de um sistema interno com Microsoft Graph e Salesforce.
- Ao escrever código de autenticação, controle de acesso (RBAC), consultas ao PostgreSQL ou chamadas às APIs do Microsoft Graph e Salesforce.
- Ao implementar a lógica de extração de contatos e disparo automático de e-mails.
- Ao revisar vulnerabilidades, permissões ou tratamento de erros nessas integrações.

## Diretrizes de Segurança por Camada

### 1. Autenticação e Escalonamento de Privilégios (Microsoft Entra ID / RBAC)

- **Identidade Corporativa:** Exija autenticação via Microsoft Entra ID (OAuth2 / OpenID Connect) com validação rigorosa de assinatura do token JWT, `aud` (Audience), `iss` (Issuer) e `exp` (Expiração). Nunca confie apenas em dados enviados pelo frontend.
- **Princípio do Menor Privilégio:** Configure escopos mínimos no App Registration do Microsoft Graph (ex: `Files.Read.Selected` ou permissões restritas apenas aos arquivos/pastas necessários, evitando `Files.ReadWrite.All` ou `Mail.Send` irrestrito).
- **RBAC (Controle de Acesso Baseado em Função):** Mapeie grupos do Entra ID ou perfis no banco para papéis explícitos (ex: `visualizador`, `operador`, `administrador`). Valide a permissão no backend antes de qualquer operação crítica ou disparo em lote.

### 2. Proteção do Banco de Dados (PostgreSQL)

- **Prevenção contra SQL Injection:** Utilize exclusivamente ORM ou queries parametrizadas (placeholders). Nunca concatene strings ou interpolações diretamente em comandos SQL.
- **Isolamento de Privilégios:** Conecte a aplicação usando um usuário PostgreSQL dedicado com permissões restritas (`SELECT`, `INSERT`, `UPDATE`) apenas nas tabelas da aplicação, sem privilégios de `SUPERUSER` ou alteração de schema em produção.
- **Conexão e Dados Sensíveis:** Exija TLS/SSL na string de conexão (`sslmode=require`) e criptografe tokens de atualização (refresh tokens) ou segredos armazenados em repouso.

### 3. Gestão de Segredos e Integração com APIs (Graph e Salesforce)

- **Variáveis de Ambiente Gratuitas (`.env`):** Carregue `CLIENT_ID`, `CLIENT_SECRET`, chaves do Salesforce e credenciais do banco exclusivamente via arquivo `.env` local (em desenvolvimento) e variáveis de ambiente nativas da plataforma de hospedagem (em produção), sem serviços pagos externos. Inclua `.env` no `.gitignore`, forneça um `.env.example` sem valores reais e restrinja a permissão de leitura do arquivo no servidor.
- **Autenticação Segura nas APIs:** Utilize fluxos OAuth2 adequados (Client Credentials ou Authorization Code com PKCE) e implemente renovação automática de tokens sem expor tokens brutos em logs.
- **Resiliência e Controle de Tráfego:** Implemente timeouts explícitos nas requisições HTTP, tratamento de rate limits (`429 Too Many Requests` com backoff exponencial) e validação de esquema (ex: Pydantic/Zod) nos payloads recebidos do Salesforce antes de processá-los.

### 4. Disparo Seguro de E-mails Automatizados

- **Validação e Sanitização de Destinatários:** Valide sintaticamente o e-mail extraído do Salesforce, remova quebras de linha (`\r`, `\n`) para bloquear Email Header Injection e aplique filtros de domínio (allowlist ou blocklist, bloqueando domínios internos críticos ou de teste quando aplicável).
- **Prevenção de Abuso e Duplicidade:** Implemente idempotência (registro de disparos realizados no PostgreSQL para evitar reenvios acidentais em loop), limite de taxa (rate limiting) por execução e trava de segurança (ex: exigir aprovação ou limite máximo por lote).
- **Sanitização de Conteúdo:** Escape variáveis dinâmicas extraídas do Salesforce ou Excel antes de inseri-las no corpo HTML do e-mail para evitar HTML/Script Injection.

### 5. Auditoria e Observabilidade

- **Logs Estruturados sem Vazamento:** Registre quem acionou o processo (ID do usuário Microsoft), timestamp, quantidade de registros processados e status dos disparos, mas mascare dados sensíveis (PII, senhas, tokens e segredos de API).
- **Tratamento de Erros:** Retorne mensagens genéricas para o usuário final e mantenha stack traces detalhados apenas nos logs internos seguros.

## Armadilhas Comuns a Evitar

- **Nunca** conceder permissão `Mail.Send` de aplicativo sem restringir via *Application Access Policy* no Exchange Online, pois isso permite enviar e-mails como qualquer caixa postal da empresa.
- **Nunca** confiar cegamente nos dados vindos da planilha do Excel ou do Salesforce sem validação de tipo e tamanho antes de gravar no PostgreSQL ou disparar comunicações.
- **Nunca** deixar endpoints de disparo ou sincronização expostos sem verificação de token e papel RBAC no servidor.
