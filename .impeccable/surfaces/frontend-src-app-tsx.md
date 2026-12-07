---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: []
---

# Superfície: aplicativo Tombamento (shell + Fila, Auditoria, Configurações, Login)

Modo: Operate. Público: suporte e implantação NDD, desktop, expediente, planilha aberta ao lado.
Tarefa: montar, conferir e confirmar o lote diário de tombamento; acompanhar auditoria e falhas; configurar rotinas.
Preservar: as 3 áreas e seus fluxos; textos e termos atuais. Evitar: visual genérico sem cara de NDD; colorido demais.
Escolha do usuário: cartão "Módulos ndd" (sketch .impeccable/mocks/decision/model-pick.html), build code-led.

## Direction contract

THESIS: Os quatro módulos arredondados do símbolo ndd viram o sistema da ferramenta: cada situação da fila é um módulo, e o módulo é o próprio filtro. Recusa o painel SaaS com cartões de métrica decorativos e azul genérico.

OWN-WORLD: Trilho lateral preto-tinta com a logo ndd oficial numa placa branca; área de trabalho em cinza-claro frio; tabelas e painéis brancos com cantos do raio do símbolo (um raio só). Ciano = pronto, violeta = bloqueado/exceção, magenta = só manual (nddPay); demais situações em neutros. Cor de marca só onde marca situação ou seleção; erro continua vermelho, alerta âmbar. Archivo como família única, escada de tamanhos curta.

STORY: O operador abre, vê em qual módulo está e quantos itens há em cada; seleciona, confere a prévia, confirma; sabe sempre se está em TESTE ou PRODUÇÃO pelo bloco de ambiente no trilho.

FIRST VIEWPORT: Trilho 232px à esquerda (logo, "Tombamento", 3 áreas, bloco de ambiente no rodapé do trilho, usuário e sair). À direita: título "Fila de Tombamento" e linha de sincronização; faixa de 6+ módulos de situação (contagem grande, rótulo, módulo ativo preenchido na cor); busca e ações; tabela branca. Barra do lote aparece fixa embaixo quando há seleção, com ação primária "Prévia e envio".

FORM: Módulos ndd, 1º da minha lista ordenada (IMPECCABLE'S PICK, escolhido pelo usuário). seed:301b00e3fafbe70b

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
