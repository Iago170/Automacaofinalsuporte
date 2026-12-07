---
name: regras-negocio-tombamento
description: Define as regras de negócio para validação cruzada entre planilhas de status e volumetria, seleção em lote com descarte individual e auditoria de tombamento de clientes. Ative sempre que o usuário pedir código, lógica de cruzamento de planilhas, regras de validação de status, fluxo de seleção em lote ou auditoria para o sistema de tombamento de clientes.
---

# Regras Negocio Tombamento

Diretrizes de negócio e mapeamento exato das planilhas reais para validar a elegibilidade de clientes cruzando a planilha de status de implantação com a planilha de volumetria, gerenciar lotes de tombamento com descarte individual e registrar auditoria.

## Quando Usar

- Ao implementar a leitura, limpeza e cruzamento entre a planilha de status (`Implantações.xlsx`) e o relatório de volumetria (`Relatório Volumetria Clientes.csv`).
- Ao construir a lógica de validação de status, correspondência entre `Produto` contratado e `TipoOperacao` emitida, ou bloqueios de inconsistência.
- Ao construir a interface ou endpoint de seleção em lote de clientes elegíveis e descarte individual para datas futuras.
- Ao estruturar o histórico, idempotência e logs de auditoria das operações manuais e em lote no PostgreSQL.

## Estrutura Real dos Arquivos e Particularidades de Leitura

### 1. Planilha de Status de Implantação (`Implantações.xlsx`)

- **Aba principal:** `Controle Implantação` (a aba `list_oculto` com `skiprows=1` serve apenas como tabela de domínio/referência dos status).
- **Cabeçalho real:** Está na linha 7 do Excel (`skiprows=6` ao ler com Pandas). As linhas 1 a 6 contêm legendas e referências de fórmulas e devem ser ignoradas.
- **Coluna de chave única:** `CNPJ` — vem formatada com máscara (`XX.XXX.XXX/XXXX-XX`) e pode conter espaços extras ou espaço não-quebrável (`\xa0`). Normalizar removendo tudo que não for dígito (`\D`) para 14 dígitos.
- **Unidade de tombamento (Múltiplos Pedidos por CNPJ):** O mesmo CNPJ pode aparecer em múltiplas linhas (ex.: contratou `CIOT` no passado e agora contratou `VPO`). A unidade de validação, seleção e idempotência deve ser a combinação `(CNPJ normalizado + Pedido + Produto)`, nunca apenas o CNPJ isolado.
- **Particularidades de colunas:**
  - `Produto`: aplicar `.strip()` antes de comparar, pois existem espaços à direita (ex.: `'CIOT '`, `'CIOT/MF '`). Valores reais: `CIOT`, `CIOT/MF`, `VPO`, `CIOT + VPO`, `CIOT/MF + VPO`.
  - Colunas com quebra de linha ou espaço no nome: `Go live\nCIOT`, `Go live\nVPO`, `SLA\nLP`, `SLA\nTreinamento`, `' Treinamento'` (espaço no início) e `Resposável` (sem o "n").
- **E-mail do cliente:** Ignorar a coluna `Email` da planilha (geralmente vazia); os dados de e-mail para disparo são obtidos via API externa.

### 2. Planilha de Volumetria (`Relatório Volumetria Clientes.csv`)

- **Encoding e delimitador:** Arquivo em UTF-16 (com BOM) separado por TAB (`\t`). Ler com `encoding='utf-16', sep='\t'`.
- **Linhas de lixo (formato exportação SQL):**
  - A primeira linha após o cabeçalho é um separador visual de hífens (`----`, `-----------`, etc.).
  - A última linha é um rodapé de contagem (ex.: `(55291 rows affected)`).
  - Filtrar mantendo apenas linhas onde `CNPJ` (após `.strip()`) contém exclusivamente dígitos (14 dígitos, já sem máscara).
- **Colunas exatas:** `CNPJ`, `Contratante`, `TipoOperacao`, `MesReferencia` (`AAAA-MM`), `Valor` (string em reais `R$ 1.234,56`), `Qtd`, `ContractorType`.
- **Coluna que comprova emissão:** `Qtd` convertida para numérico com `Qtd > 0`, combinada com `TipoOperacao` (`CIOT COM MF`, `CIOT SEM MF`, `Pedágio`).

## Fluxo e Regras de Negócio

### 1. Cruzamento e Validação de Elegibilidade (Produto × TipoOperacao)

- **Regra de Ouro (Garantia de Emissão por Produto Contratado):** A presença na volumetria só comprova emissão se o CNPJ tiver `Qtd > 0` para todos os produtos contratados naquela linha/pedido:
  - `CIOT` → exige emissão em `CIOT SEM MF` ou `CIOT COM MF`.
  - `CIOT/MF` → exige emissão em `CIOT COM MF`.
  - `VPO` → exige emissão em `Pedágio`.
  - `CIOT + VPO` ou `CIOT/MF + VPO` → exige emissão simultânea de CIOT (`CIOT COM MF` / `CIOT SEM MF`) E de `Pedágio`. Se o cliente emitiu apenas um dos dois, não libera o tombamento.

### 2. Regras por Status (`Controle Implantação` → coluna `Status`)

- **Fluxo direto (sem etapa intermediária de Hypercare):** O status `Em Hypercare` não é usado como transição pela automação. Assim que o cliente comprova emissão de todos os produtos contratados na volumetria, já está apto para tombamento direto (fila de tombamento / `Pendente tombar para suporte` → após tombamento concluído, `Implantação finalizada`).
- **Elegíveis para ação da automação:**
  - `Pendente tombar para suporte`: entra na fila de tombamento somente se a emissão do(s) produto(s) contratado(s) estiver comprovada na volumetria. Se não constar emissão compatível na volumetria, bloquear o tombamento e sinalizar como `Status Inconsistente / Sem Emissão` para revisão manual.
  - `Pendente 1ª Emissão`, `Emissão Parcial - Pendente VPO` e `Emissão Parcial - Pendente CIOT`: se a automação comprovar na volumetria que todos os produtos contratados já foram emitidos, altera/libera diretamente para tombamento (`Pendente tombar para suporte` / fila de tombamento, e `Implantação finalizada` após o tombamento).
- **Protegidos — Nunca alterar automaticamente:**
  - Qualquer status contendo `- nddPay` (case-insensitive, ex.: `Pendente Preencher Onboarding - nddPay`, `Pendente preencher KYC - nddPay`, `Aguardando abertura de conta - nddPay`, `Revisar docs enviados - nddPay`, `Abertura de conta negada - nddPay`) — nunca entram no lote padrão nem são alterados automaticamente. **Decisão de 2026-12-03:** podem ser tombados como exceção, por decisão humana, com motivo obrigatório; o envio atualiza a planilha para o status final e registra motivo e autor na auditoria.
  - `Em Hypercare` e `Suporte Premium VIP` — ignorar e nunca alterar pela automação.
- **Ignorar na fila de tombamento:**
  - `Implantação finalizada` (já tombado), `Desistência`, `Churn - Implantação`, `Standby`, `Pendencia Comercial`, `Pendente Cadastro`, `Pendente Integração`, `Pendente Treinamento`, `Aguardando Documentos`, `Aguardando Preencher LP`, `Revisando Documentos`, `Aguardando abertura de conta`, `Aguardando Raspagem de Conta`, `Treinamento Gravado`, `Sem retorno do cliente`, `Pendente ajuste em banco`.

### 3. Seleção em Lote e Descarte Individual

- **Fila de Elegíveis:** Exiba apenas os itens `(CNPJ + Pedido + Produto)` aprovados na validação cruzada como disponíveis para seleção múltipla em lote.
- **Descarte para Execução Futura:** Permita que o operador desmarque ou descarte itens específicos do lote atual (ex.: selecionar 60 e descartar 2).
- **Persistência do Descarte:** Itens descartados não devem ser marcados como erro nem bloqueados permanentemente; devem permanecer elegíveis na fila para os lotes dos dias seguintes.

### 4. Execução do Tombamento e Auditoria (PostgreSQL)

- **Processamento Isolado por Item:** Processe o lote item a item dentro de transações seguras para que a falha na API do Salesforce ou no disparo de e-mail de um item não interrompa nem duplique os demais.
- **Registro de Auditoria:** Para cada item tombado ou descartado manualmente, grave no PostgreSQL:
  - Identificadores do item (CNPJ normalizado, Pedido, Produto e Cliente).
  - ID e e-mail do usuário operador que executou o lote.
  - Nome de quem realizou o tombamento (`performed_by`): em PRODUÇÃO é sempre o usuário logado; no modo TESTE (homologação) é o nome digitado na confirmação do lote.
  - Data e hora exata da operação.
  - Status anterior, novo status aplicado e status do disparo de e-mail (e-mail obtido via API externa).

## Armadilhas Comuns a Evitar

- **Nunca** transicionar clientes para `Em Hypercare`; emitindo todos os produtos contratados, o cliente já pode ser tombado diretamente.
- **Nunca** liberar o tombamento apenas pelo status `Pendente tombar para suporte` sem confirmar `Qtd > 0` na volumetria para todos os produtos contratados na linha.
- **Nunca** tocar em `Em Hypercare` ou `Suporte Premium VIP`, nem incluir registros `- nddPay` em lote padrão (só como exceção com motivo).
- **Nunca** bloquear um novo tombamento de um CNPJ apenas porque ele já teve outro Pedido/Produto tombado anteriormente; a idempotência deve verificar `(CNPJ, Pedido, Produto)`.
- **Nunca** ler `Implantações.xlsx` sem `skiprows=6` na aba `Controle Implantação`, nem ler o CSV de volumetria sem `encoding='utf-16', sep='\t'` e filtro das linhas de hífen e rodapé `(N rows affected)`.
- **Nunca** excluir definitivamente um item da base quando ele for descartado de um lote diário; o descarte é apenas o adiamento para um próximo lote.
