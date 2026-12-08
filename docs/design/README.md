# Design System

The Mini App follows SRS section 16.8 and the SRS 27 anti-slop checklist: deep neutral surfaces,
one electric-blue accent, disciplined semantic colors, tabular financial numerals and a calm,
iOS-like feel. Dark is the default; light is a first-class theme. Both fa/RTL and en/LTR are
first-class.

Tokens live in `apps/web/src/design/tokens.css`, Tailwind mappings in
`apps/web/tailwind.config.ts`, and every primitive is rendered on the developer `/design` route.

## Foundations

- **Surfaces:** `bg`, `surface-1..3`, hairline `line`; elevation comes from layered surfaces and
  soft borders, not heavy shadows.
- **Text:** `text-1` primary, `text-2` secondary, `text-3` muted. In dark, `text-3` is `#8a96ae`;
  in light, `#5f6b80`. All text tokens clear 4.5:1 on every surface.
- **Accent:** `accent` is the readable text/icon blue; `accent-strong` is the solid fill used with
  white text. Semantic `positive`, `negative`, `warning` and `info` follow the same split: readable
  text token plus a stronger solid fill where needed.
- **Spacing:** 4-pt scale (`--space-1..8` = 4–32 px). Cards use 16–20 px padding and 12–16 px gaps.
- **Radius:** chip 999 px, button/input 14 px, card 20 px, sheet 28 px.
- **Typography:** Inter Variable and Vazirmatn Variable, self-hosted with `font-display: swap`.
  Sizes: 32/22/17/15/12 px; financial values use `tabular-nums` and LTR digit order.
- **Motion:** 120 ms tap, 200 ms small state, 300 ms screen; `--ease-out`
  `cubic-bezier(0.2, 0.8, 0.2, 1)`. `prefers-reduced-motion` collapses motion to 0.01 ms.

## Primitives

Button, IconButton, Card, ListRow, Badge, Banner, Chip, Segmented, Tabs, Switch, Slider,
NumberStepper, Select, TextField, ProgressRing, Sparkline, StateView and Skeleton. Charts
(equity, price, compare) are feature components above the primitives.

Rules:

- Every interactive control has a visible 2 px accent focus ring and at least a 44 px touch target.
- Icon-only controls carry an `aria-label`; decorative icons are `aria-hidden`.
- Loading uses `aria-busy` and a status label; field errors use `role="alert"` and
  `aria-describedby`; dialogs trap focus, close on Escape and restore focus.
- Empty states use one line icon, a title, one sentence and one primary action.
- Numbers are localized with `Intl`; financial identifiers and symbols stay LTR inside RTL.

## RTL and language

- The shell mirrors navigation and header order in RTL. Numeric blocks that opt into `dir="ltr"`
  are right-aligned inside an RTL document so values line up under their labels.
- Persian copy uses Persian punctuation, half-spaces and native terms. Latin text is limited to
  identifiers such as EURUSD, MT5, CSV and JSON.
- All copy lives in `apps/web/src/locales/en.json` and `fa.json`; no user-facing literals.

## Screenshots

- Final `/design` and home matrix: `final-design-{dark,light}-{en,fa}.png` and
  `final-home-{dark,light}-{en,fa}.png` in [`screenshots/`](screenshots/).
- Feature flows: `p5-*` backtest, `p6-*` stats, `p7-*` paper, `p9-*` upgrade and `p10-*` admin in
  this folder, all in dark/light x en/fa. Full-page captures show the fixed tab bar at its viewport
  position; that is a screenshot artifact, not a layout gap.

## Verification

- [Accessibility audit](../verification/accessibility.md) - axe WCAG 2.1 AA, touch, keyboard, RTL,
  reduced motion and the manual screen-reader checklist.
- [Design and copy review](../verification/design-review.md) - anti-slop checklist, findings and
  screenshot index.
- [Frontend performance](../verification/frontend-performance.md) - bundle and FCR budgets.

## Source of truth

The SRS wins over this document. `ui-ux-pro-max` may inform reviews but its generic palettes and
fonts do not override the SRS tokens.
