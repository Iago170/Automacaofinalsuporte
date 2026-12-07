---
name: Tombamento ndd
description: Ferramenta interna de suporte e implantação NDD para montar, conferir e confirmar o lote diário de tombamento.
colors:
  ink: "#0b0b0c"
  ink-soft: "#1c1d21"
  ground: "#f2f3f5"
  surface: "#ffffff"
  line: "#dcdfe4"
  line-hover: "#c3c8d0"
  muted: "#4b5260"
  placeholder: "#636a78"
  select: "#e9ebf1"
  rail-text: "#c9ccd3"
  rail-text-quiet: "#a9adb6"
  rail-divider: "#2c2e33"
  mark-protected: "#4b5260"
  mark-standby: "#8a919e"
  mark-open: "#b6bcc6"
  ndd-cyan: "#1ed6c8"
  ndd-cyan-ink: "#0a7c74"
  ndd-cyan-tint: "#e2f9f7"
  ndd-violet: "#7b3fe4"
  ndd-violet-ink: "#5b2bb8"
  ndd-violet-tint: "#f0e9fd"
  ndd-magenta: "#e0198c"
  ndd-magenta-fill: "#c2107a"
  ndd-magenta-ink: "#a50f68"
  ndd-magenta-tint: "#fce8f3"
  danger: "oklch(51.4% 0.222 16.935)"
  danger-hover: "oklch(45.5% 0.188 13.697)"
  danger-tint: "oklch(96.9% 0.015 12.422)"
  danger-border: "oklch(81% 0.117 11.638)"
  danger-text: "oklch(41% 0.159 10.272)"
  error-tint: "oklch(93.6% 0.032 17.717)"
  error-border: "oklch(70.4% 0.191 22.216)"
  error-text: "oklch(39.6% 0.141 25.723)"
  warning-tint: "oklch(98.7% 0.022 95.277)"
  warning-tint-hover: "oklch(96.2% 0.059 95.617)"
  warning-border: "oklch(87.9% 0.169 91.605)"
  warning-text: "oklch(41.4% 0.112 45.904)"
  env-test: "oklch(87.9% 0.169 91.605)"
  env-production: "oklch(58.6% 0.253 17.585)"
typography:
  display:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "1.875rem"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: 1.333
    letterSpacing: "-0.025em"
  count:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "28px"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.025em"
    fontFeature: "\"tnum\""
  title:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: 1.5
  body:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.43
    fontFeature: "\"tnum\""
  body-dense:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: 1.333
    fontFeature: "\"tnum\""
  label:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.333
  table-header:
    fontFamily: "Archivo Variable, Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 700
    lineHeight: 1.333
    letterSpacing: "0.05em"
rounded:
  ndd: "8px"
  module: "3px"
  module-lg: "4px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  2xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.ndd}"
    padding: "8px 14px"
  button-primary-hover:
    backgroundColor: "{colors.ink-soft}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.ndd}"
    padding: "8px 14px"
  button-secondary-hover:
    backgroundColor: "{colors.ground}"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.ndd}"
    padding: "8px 14px"
  button-danger-hover:
    backgroundColor: "{colors.danger-hover}"
  button-warning:
    backgroundColor: "{colors.warning-tint}"
    textColor: "{colors.warning-text}"
    typography: "{typography.label}"
    rounded: "{rounded.ndd}"
    padding: "8px 14px"
  button-small:
    padding: "4px 10px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body-dense}"
    rounded: "{rounded.ndd}"
    padding: "8px 12px"
  section-card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.ndd}"
    padding: "20px"
  rail:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface}"
    width: "232px"
  rail-nav-item:
    textColor: "{colors.rail-text}"
    typography: "{typography.label}"
    rounded: "{rounded.ndd}"
    padding: "10px 12px"
  rail-nav-item-active:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
  env-block-test:
    backgroundColor: "{colors.env-test}"
    textColor: "{colors.ink}"
    rounded: "{rounded.ndd}"
    padding: "10px 12px"
  env-block-production:
    backgroundColor: "{colors.env-production}"
    textColor: "{colors.surface}"
    rounded: "{rounded.ndd}"
    padding: "10px 12px"
  status-module-ready:
    backgroundColor: "{colors.ndd-cyan-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.ndd}"
    padding: "12px 14px"
  status-module-ready-active:
    backgroundColor: "{colors.ndd-cyan}"
    textColor: "{colors.ink}"
  status-module-blocked:
    backgroundColor: "{colors.ndd-violet-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.ndd}"
    padding: "12px 14px"
  status-module-blocked-active:
    backgroundColor: "{colors.ndd-violet}"
    textColor: "{colors.surface}"
  status-module-manual:
    backgroundColor: "{colors.ndd-magenta-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.ndd}"
    padding: "12px 14px"
  status-module-manual-active:
    backgroundColor: "{colors.ndd-magenta-fill}"
    textColor: "{colors.surface}"
  status-module-neutral:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.ndd}"
    padding: "12px 14px"
  status-module-neutral-active:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface}"
  verdict-badge:
    typography: "{typography.label}"
    rounded: "{rounded.ndd}"
    padding: "2px 8px"
  table-row-selected:
    backgroundColor: "{colors.select}"
  batch-bar:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.ndd}"
    padding: "12px 20px"
  logo:
    textColor: "#ffffff"
    height: "32px"
---

# Design System: Tombamento ndd

## Overview

**Creative North Star: "Módulos ndd"**

The four rounded modules of the ndd symbol became the tool's system. Every queue situation is a module, and the module is the filter itself: the operator sees which module is active and how many items each holds, before reading a single row. The world refuses the SaaS dashboard of decorative metric cards and generic blue; the only colour on screen is colour that means something.

The shell is a black-ink rail (232px) carrying the ndd logo (vector, white wordmark, symbol in its own colours) directly on the ink, three areas, and the environment block pinned to its foot. The workspace is cool light grey; tables, panels and dialogs are white sheets with hairline borders and the symbol's single 8px corner. Density is operational: 12px type dominates, tables are full-bleed within their panel, and the page is built to sit beside an open spreadsheet on a desktop during working hours. On narrow screens the rail collapses to a top bar and table rows restack into a two-column grid.

Brand colour is scarce on purpose. Cyan, violet and magenta carry three fixed queue states and nothing else; everything else is ink, white and a short neutral grey ladder. Errors stay rose/red, warnings stay amber, so a brand hue can never be mistaken for an alarm.

**Key Characteristics:**
- Black-ink rail, cool-grey ground, white sheets, one 8px radius.
- Three brand hues bound to three queue states; all other states neutral.
- Primary action is ink, never a brand colour.
- Environment (TESTE amber / PRODUÇÃO rose) always visible in the rail.
- Archivo as the single family, tabular figures everywhere, a short size ladder.
- Flat surfaces; shadow only on things that float (dialogs, popovers, toasts, the batch bar).

## Colors

Ink and cool neutrals do the work; three saturated brand hues are reserved as state signals, and the semantic rose/red and amber sit outside the brand entirely.

### Primary
- **Wordmark Ink** (ink): the black of the ndd wordmark. Rail background, primary buttons, active neutral status modules, the dispatched ("Tombado") badge, checkbox and radio accent, body text.
- **Soft Ink** (ink-soft): hover for ink buttons and rail items only.

### Secondary (state signals, from the ndd symbol)
- **Module Cyan** (ndd-cyan): "Pronto para tombar". Active fill of the Ready module, its mark, its badge border, and the module mark in the batch bar (the batch is made of ready items). Text on cyan is always ink.
- **Module Violet** (ndd-violet): "Bloqueado" and its exceptions (including the global TMS-block notice). Active fill of the Blocked module, white text. Violet also holds one non-state job: the focus outline, input focus border and caret on light surfaces.
- **Module Magenta** (ndd-magenta / ndd-magenta-fill): "Só manual (nddPay)". The mark and borders use magenta; the active module fill uses the deeper magenta-fill so white text passes contrast.
- **-ink variants** (ndd-cyan-ink, ndd-violet-ink, ndd-magenta-ink): the dark versions used as text on white or tint for badges (AA contrast).
- **-tint variants** (ndd-cyan-tint, ndd-violet-tint, ndd-magenta-tint): idle module and badge backgrounds.

### Tertiary (semantic, outside the brand)
- **Danger Rose** (danger, danger-hover, danger-tint, danger-border, danger-text): destructive buttons, form and login error alerts, the "Sem e-mail no Salesforce" warning in rows.
- **Error Red** (error-tint, error-border, error-text): the "Erro" verdict badge.
- **Warning Amber** (warning-*): warning buttons, the exception-count chip in the batch bar, "Adiado hoje", the local dev-mode heading.
- **Environment** (env-test amber, env-production rose): the rail's environment block only.

### Neutral
- **Cool Ground** (ground): workspace background, sticky table header, hover row, disabled input fill.
- **Sheet White** (surface): tables, cards, inputs, idle neutral modules.
- **Hairline** (line), **Hairline Hover** (line-hover): every border; secondary button and neutral module hover border.
- **Slate Muted** (muted): secondary text, hints, group labels; also the Protected module mark.
- **Placeholder** (placeholder): input placeholders.
- **Neutral Selection** (select): selected table rows and their sticky cells.
- **Rail greys** (rail-text, rail-text-quiet, rail-divider): inactive nav text, user role, and the divider above the user block on the ink rail.
- **Mark greys** (mark-protected, mark-standby, mark-open, plus ink for Já tombados): the solid marks of the neutral status modules, each a distinct step so the modules read apart without colour.

### Named Rules
**The State-Only Brand Rule.** Cyan means ready, violet means blocked, magenta means manual-only. A brand hue appears only where it marks that state (module, mark, badge, state notice). It is never a button, never row selection, never decoration. The single sanctioned exception is violet as the focus indicator on light surfaces (cyan on the ink rail).

**The Ink Action Rule.** The primary action is ink with white text. No screen promotes an action with a brand hue.

**The Alarm Stays Alarm Rule.** Errors and destructive actions are rose/red; warnings and exceptions are amber. Neither role is ever handed to a brand colour, and no brand colour is ever used to signal danger.

**The Solid Mark Rule.** Neutral status marks are solid squares in distinct greys. Never hollow: a hollow rounded square reads as a checkbox in a list of selectable rows.

**The Neutral Selection Rule.** A selected row is tinted with the neutral select grey, never a state colour, so selection can never be confused with a row's situation.

## Typography

**Display Font:** Archivo Variable (with Archivo, system-ui, -apple-system, sans-serif)
**Body Font:** the same family; there is no second face.

**Character:** One sturdy grotesque doing every job, separated by weight (400 / 600 / 700 / 800) rather than by family. Tabular figures are on globally so counts, CNPJs and dates align in columns.

### Hierarchy
- **Display** (700, 1.875rem, 1.25, -0.025em): the "Tombamento" heading on the login panel.
- **Headline** (700, 1.5rem, -0.025em): page title on the queue.
- **Count** (800, 28px, line-height 1, -0.025em, tabular): the item count inside each status module. The largest number on the working screen.
- **Title** (700, 1rem): section card titles and the login card heading.
- **Body** (400, 0.875rem, 1.43): page intro lines (max 70ch), batch bar summary, login copy.
- **Body dense** (400, 0.75rem): table cells, inputs, hints, notices. The default working size.
- **Label** (600, 0.75rem): buttons, form labels, nav items, badge text, module labels, status group labels.
- **Table header** (700, 0.75rem, 0.05em, uppercase, muted on ground): column headers only.

### Named Rules
**The One Family Rule.** Archivo is the only family. Hierarchy comes from weight and the short ladder above, not from a second face.

**The Tabular Rule.** Numbers are tabular everywhere (set on body). Counts and identifiers must line up.

## Layout

Two-part shell. On large screens (lg, 1024px+) a sticky full-height ink rail 232px wide sits left; the main area is centred to max 1480px with 32px horizontal padding (20px below lg) and 24px vertical. Below lg the rail becomes a wrapping top bar: logo, nav on its own row, environment block kept visible at the right.

Vertical rhythm on a page is 16px between blocks. Status modules sit in three labelled groups ("Fila do dia", "Precisam de atenção", "Outros") with 24px between groups and 8px between modules, min width 136px; on mobile they become a two-column grid. The search/actions strip is a white sheet with 12px padding. The table scrolls inside its sheet (max height viewport minus 17rem) with a sticky header and sticky first (checkbox) and last (actions) columns; below md each row becomes a grid of a 28px checkbox column and a content column, with secondary columns hidden.

When rows are selected, the batch bar floats 16px from the bottom and sides (offset past the rail on lg) and the page gains 96px bottom padding so nothing hides under it.

The login is a two-column grid on lg (ink brand panel 0.9fr, form 1.1fr), stacking on small screens; the form card is max 28rem with 28px padding.

## Elevation & Depth

Flat by default. Depth is conveyed by tone (ink rail, grey ground, white sheets) and 1px hairline borders. Shadows exist only on elements that float above the page, and all are soft, negative-spread, slate or ink tinted.

### Shadow Vocabulary
- **Float high** (`box-shadow: 0 12px 40px -12px rgba(15,23,42,0.35)`): dialogs.
- **Float** (`box-shadow: 0 12px 32px -12px rgba(15,23,42,0.35)`): popovers (TMS filter); the batch bar uses the same shape in ink, `rgba(11,11,12,0.35)`.
- **Float low** (`box-shadow: 0 8px 24px -10px rgba(15,23,42,0.3)`): toasts.

### Named Rules
**The Only-Floaters-Cast Rule.** Cards, tables, modules and the rail never carry a shadow. If it does not float over content, it is flat.

## Shapes

**The One Radius Rule.** Every container, button, input, badge, module, and environment block uses the single 8px corner taken from the ndd symbol's modules. The only smaller corners are the module marks themselves (10px square at 3px, 14px square at 4px), which keep the symbol's proportion of corner to side (about 30%).

Borders are 1px hairlines in the line grey; ink borders appear only on the active neutral module, the primary button and the floating batch bar. Brand-coloured borders appear only on state modules and state badges.

## Components

### Buttons
Compact and quiet; colour signals consequence, not brand.
- **Shape:** the system corner (8px), 1px border matching the fill.
- **Primary:** ink fill, white label (600, 12px), 8px 14px; hover to soft ink. Used for "Revisar e tombar", login.
- **Secondary:** white with hairline border, ink label; hover lightens to ground and the border to line-hover. Row actions, pagination, clear selection.
- **Danger:** rose fill, white label; hover deepens. **Warning:** amber tint, amber border, dark amber label.
- **Small:** 4px 10px for row and pagination actions.
- **Focus:** 2px violet outline offset 2px. **Disabled:** 50% opacity, not-allowed cursor.
- Icons are Lucide at 14px, gap 6px.

### Inputs / Fields
- **Style:** white, hairline border, 8px corner, 8px 12px, 12px text, placeholder grey.
- **Focus:** border turns violet plus a 2px violet ring at 25% opacity.
- **Disabled:** ground fill, muted text.
- Labels are 600 12px ink, 4px above; hints are 12px muted, 4px below. Checkboxes and radios use the ink accent.

### Cards / Containers
- **Corner Style:** 8px. **Background:** white on ground. **Border:** 1px line. **Shadow:** none.
- **Internal Padding:** 20px for section cards, 12px for strips, 28px for the login card.

### Status Modules (signature component)
The queue's filter tablist. Each module shows a mark, a label (600 12px) and a count (800 28px), padded 12px 14px.
- **Ready / Blocked / Manual:** idle on the state's tint with a translucent state border (45% cyan, 35% violet/magenta) and ink text; hover brings the border to full strength; active fills with the state colour (cyan with ink text; violet and magenta-fill with white text).
- **Protected / Stand-by / Todos em aberto / Já tombados:** idle white with hairline border; active ink with white text. Each carries its distinct solid grey mark.
- When active, the mark switches to the current text colour at 80% opacity.
- Arrow keys move between modules (WAI-ARIA tablist); the active module's description appears below as a muted info line.

### Verdict Badges
8px corner, 1px border, 2px 8px, 600 12px label with a 14px Lucide icon. Ready, Blocked and Manual use their tint, -ink text and full-strength border; Protected uses ground with a mid-grey border; Stand-by, Finalizado and Ignorado are white with hairline and muted or ink text; Tombado is solid ink with white text; Erro is the red set.

### Table
White sheet, 12px text, cells 10px 12px with 1px bottom hairlines. Header is sticky on ground, uppercase tracked muted labels; sortable headers append a 12px sort icon. Rows hover to ground; selected rows take the neutral select tint, including the sticky cells.

### Navigation (rail)
Ink rail; logo, then "Tombamento" in bold white. Nav items are 600 12px with a 16px icon, 10px 12px padding, 8px corner: inactive rail grey, hover soft ink with white text, active a white pill with ink text. Focus on the rail is a cyan outline, since violet would vanish on ink.

### Environment Block
Always rendered in the rail. TESTE: amber fill, ink text. PRODUÇÃO: rose fill, white text. Shield icon, bold uppercase environment name, and on lg a one-line consequence ("Homologação: nada sai para clientes" / "E-mails vão para clientes reais").

### Batch Bar
Appears only with a selection: a floating white sheet with an ink border and the ink float shadow. Left: a cyan module mark and the item count (14px bold), an amber exception chip when exceptions are selected. Right: secondary "Limpar seleção" and the ink primary action.

### Logo
Inline SVG (`NddLogo`), reconstructed geometrically from the official PNG (262 x 148) by measuring each shape at the pixel, so it stays sharp at any size. The symbol keeps its file colours (cyan #00EECE, violet #8C00FF, magenta #FF0198); the wordmark uses currentColor: white on the ink rail and login panel, ink on light surfaces. No plate. Heights: 28px in the mobile top bar, 32px on the rail, 40px on the login panel. If the company supplies an official vector, it replaces this reconstruction.

## Do's and Don'ts

### Do:
- **Do** bind cyan, violet and magenta to ready, blocked and manual-only, and only to those.
- **Do** make the primary action ink with white text, hover soft ink.
- **Do** keep errors rose/red and warnings amber.
- **Do** keep the environment block (TESTE amber, PRODUÇÃO rose) visible in the rail at every breakpoint.
- **Do** use the single 8px corner on every container, control and badge; marks keep the symbol's 30% corner ratio.
- **Do** give neutral status marks solid, distinct greys.
- **Do** tint selected rows with the neutral select grey.
- **Do** use Archivo for everything, with tabular figures.
- **Do** keep surfaces flat; shadow only dialogs, popovers, toasts and the batch bar.
- **Do** use the `NddLogo` component, white wordmark on ink; swap in an official vector file if the company provides one.

### Don't:
- **Don't** put a brand colour on a button, on row selection, or on decoration.
- **Don't** use a brand colour for error or warning, or rose/amber for a queue state.
- **Don't** draw neutral marks hollow; a hollow square reads as a checkbox.
- **Don't** introduce a second radius or a second font family.
- **Don't** put the logo on a white plate over the ink rail, recolour the symbol, or stretch it.
- **Don't** add decorative metric cards or generic blue; the status modules are the only counts on the queue.
- **Don't** add shadows to cards, tables, modules or the rail.
