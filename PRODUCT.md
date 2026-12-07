# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Equipes de **suporte e implantação da NDD**. Operadores montam e enviam os lotes de tombamento do dia; coordenadores autorizam exceções, ajustam configurações e acompanham a auditoria. Uso em desktop, durante o expediente, muitas vezes com a planilha de implantação aberta ao lado. O sistema será publicado internamente na rede da empresa (perfil Visualizador existe para consulta).

## Product Purpose

Automação **assistida** do tombamento: a passagem de clientes da implantação para o suporte depois que a emissão dos produtos contratados (CIOT, VPO e combinações) é comprovada na volumetria. O sistema sincroniza a planilha de implantação e a volumetria, cruza com o Salesforce para achar o contato, classifica cada pedido (pronto, bloqueado, só manual, protegido etc.), monta o e-mail de boas-vindas e só dispara mediante confirmação humana. Sucesso é tombar o lote do dia sem erro, sem duplicidade e com rastro completo de quem fez, por quê e quando.

## Positioning

Não é disparo automático: nenhum e-mail sai sem uma pessoa confirmar o lote. A decisão é da equipe; o sistema prova a elegibilidade (evidência de volumetria + Salesforce), impede erros (idempotência por CNPJ + Pedido + Produto, proteção de Hypercare/VIP) e registra tudo em auditoria imutável.

## Operating Context

- Fila de tombamento com abas por situação; seleção de itens; prévia do e-mail; confirmação do lote com autorização e motivo para exceções.
- Ambiente **TESTE (homologação)**: e-mails vão para um endereço de teste, a planilha não muda e o nome de quem tomba é digitado. **PRODUÇÃO**: e-mails para clientes reais e autor = usuário logado.
- A planilha de implantação (SharePoint) é editada por mais de 10 pessoas; o sistema grava o status final em lote uma vez por dia, no horário configurado.
- Rotinas agendadas: sincronização da manhã, relatório diário ao coordenador, gravação diária na planilha.
- Login corporativo Microsoft Entra ID; perfis ADMIN, COORDENADOR, OPERADOR, VISUALIZADOR.

## Capabilities and Constraints

- Termos do domínio a manter: tombamento/tombar, lote, fila, pedido, CNPJ, produto, TMS, nddPay, Hypercare, VIP, volumetria, write-back/gravação na planilha, homologação.
- Itens "- nddPay" e bloqueados só entram como exceção, com motivo obrigatório; Hypercare/VIP nunca são enviados.
- Limite de itens por lote configurável (padrão 100).
- Interface em português do Brasil.

## Brand Commitments

- Marca da empresa: **ndd** (wordmark minúsculo em preto + símbolo de quatro formas arredondadas em ciano/turquesa, magenta e violeta, sobre branco). É a única referência de marca disponível; não há manual de marca, fontes ou SVG oficiais à mão.
- A barra do topo apresenta a **logo ndd + "Tombamento"**, como ferramenta interna da NDD.

## Evidence on Hand

- Logo ndd em PNG enviado pelo usuário (a ser copiado para `frontend/public/`). Não existe versão vetorial oficial; não inventar uma.
- Sem depoimentos, métricas de uso ou casos publicados: não fabricar.

## Product Principles

1. **Humano decide, sistema prova.** Toda ação que alcança cliente ou planilha passa por confirmação explícita e mostra a evidência que a justifica.
2. **Nada sem rastro.** Quem, por quê, quando e com qual autorização fica visível e auditável.
3. **Errar é caro, então mostrar antes.** Prévia, avisos e travas vêm antes do envio, não depois.
4. **Ritmo de rotina.** A tela serve quem tomba lotes todo dia: escaneável, previsível e rápida, sem cerimônia.
