---
name: codigo-limpo-manutenivel
description: Garante código modular, legível e fácil de manter por humanos em projetos Python (backend) e React (frontend). Ative sempre que o usuário pedir para criar, refatorar, estruturar ou revisar código, arquivos, funções, componentes ou arquitetura de software.
---

# Codigo Limpo Manutenivel

Diretrizes para gerar código estruturado, previsível e fácil de dar manutenção por humanos em backends Python e frontends React, evitando arquivos monolíticos e alterações destrutivas.

## Quando Usar

- Ao criar novos módulos, endpoints, serviços, parsers ou componentes React.
- Ao refatorar código existente ou corrigir bugs sem reescrever arquivos inteiros.
- Ao definir a estrutura de pastas, contratos de dados e tratamento de erros do projeto.

## Regras Gerais (Backend e Frontend)

### 1. Separação de Responsabilidades

- Nunca misture leitura de arquivos, regra de negócio, acesso a banco de dados e chamadas de API externa no mesmo arquivo.
- Cada arquivo deve ter um propósito claro e previsível, organizado por camadas.

### 2. Funções Curtas e Legíveis

- Mantenha funções e métodos entre 20 e 40 linhas. Se crescer além disso, extraia subfunções com nomes autoexplicativos que descrevam a intenção (ex.: `validar_emissao_pacote_ciot_vpo()`).
- Evite aninhamento profundo de `if/else` (máximo 2 níveis); prefira retornos antecipados (*early return*).

### 3. Zero Valores Mágicos

- Centralize textos de status, nomes de abas, nomes de colunas, timeouts e URLs em arquivos dedicados de constantes ou configuração (`constants.py` / `config.py` no backend; `constants.ts` ou `constants.js` no frontend).
- Se uma regra ou coluna de planilha mudar no futuro, a alteração deve ocorrer em um único lugar.

### 4. Alterações Cirúrgicas

- Ao corrigir ou evoluir código existente, altere apenas o bloco ou função necessária.
- Nunca reescreva um arquivo inteiro sem necessidade e nunca remova comentários ou validações existentes sem motivo explícito.

### 5. Comentários Úteis e Logs Claros

- Comente o **porquê** de regras de negócio ou exceções técnicas (ex.: `# skiprows=6 porque as linhas 1-6 da aba são legendas`), nunca o óbvio que o próprio código já diz.
- Proibido silenciar erros (`except: pass` ou `catch {}`). Todo erro deve registrar contexto útil: qual etapa falhou, qual identificador estava sendo processado e a mensagem técnica.

## Padrões para Backend (Python)

- **Estrutura de pastas sugerida:**
  - `config/` (variáveis de ambiente e constantes de domínio)
  - `parsers/` (leitura e limpeza de Excel/CSV)
  - `services/` (regras de negócio puras, sem SQL ou HTTP direto)
  - `repositories/` (queries PostgreSQL e transações)
  - `integrations/` (clientes HTTP para Salesforce, e-mail e APIs externas)
  - `routes/` ou `api/` (endpoints, validação de entrada e resposta HTTP)
- **Tipagem obrigatória:** Use *type hints* em todas as assinaturas de função e modelos Pydantic (ou `dataclasses`) para entrada e saída de dados entre camadas.
- **Erros específicos:** Capture exceções específicas (`ValueError`, `KeyError`, `HTTPStatusError`) em vez de `Exception` genérico sempre que possível, propagando erros de domínio claros para a camada de rota.

## Padrões para Frontend (React)

- **Estrutura de pastas sugerida:**
  - `components/` (componentes visuais reutilizáveis e pequenos)
  - `pages/` (telas que compõem componentes e conectam hooks)
  - `hooks/` (lógica de estado, filtros e chamadas assíncronas)
  - `services/` (chamadas à API backend isoladas com `fetch`/`axios`)
  - `utils/` (formatação de CNPJ, datas e helpers puros)
- **Componentes focados:** Separe lógica de negócio/requisição em *custom hooks* (`useLoteTombamento`) para manter o JSX limpo e focado apenas em renderização.
- **Estados explícitos:** Toda tela que consome API deve tratar claramente os estados de carregamento (`loading`), erro (`error`) e lista vazia (`empty`), sem deixar o usuário sem feedback.

## Armadilhas Comuns a Evitar

- **Nunca** gerar um único arquivo de código-fonte ("God file") com mais de 250-300 linhas de lógica concentrando várias responsabilidades (exceção para arquivos puramente de constantes, migrações ou fixtures de teste).
- **Nunca** espalhar strings literais de status ou nomes de colunas em vários arquivos diferentes.
- **Nunca** acoplar regras de negócio diretamente dentro de rotas HTTP (Python) ou dentro de handlers `onClick` gigantes (React).
- **Nunca** engolir exceções silenciosamente sem logar o contexto da falha.
