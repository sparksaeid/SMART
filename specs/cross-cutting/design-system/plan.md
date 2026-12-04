# Implementation Plan: Design System and UX

**Feature**: `cross-cutting/design-system`
**Status**: Planned
**Constitution**: principle VI

## Foundation

```
apps/web/src/design/
  tokens.css          CSS variables: color, spacing, radii, elevation, motion, z-index
  typography.css      Inter + Vazirmatn, scale, tabular numbers
  theme.ts            auto/dark/light, Telegram theme mapping
  primitives/         Button, Card, ListRow, Sheet, Modal, Toast, Tabs, ...
  charts/             ChartContainer, Sparkline, EquityChart, PriceChart, Heatmap
  schema-form/        field registry + useSchemaForm (shared with P3)
  DesignRoute.tsx     /design showcase
```

- Tailwind config maps utilities to CSS variables; components never contain raw colors or spacing.
- Fonts are self-hosted WOFF2 in `apps/web/src/assets/fonts/` with `font-display: swap`.
- Theme = Auto follows Telegram safe background/text values only when contrast >= AA; otherwise the
  SRS tokens win.
- `AnimatedNumber` uses a single requestAnimationFrame loop and tabular numerals; no layout shift.
- Sheets use `AnimatePresence` + a spring; drag-to-dismiss is a small gesture hook, not a library.

## Component rules

- One component per file, < 300 lines; variants via typed props, not boolean soup.
- Radix/headless primitives may be used for focus/dialog behavior, fully restyled; no default look.
- Icons: Lucide 1.75 stroke, 20/24 px; the brand mark is a custom SVG.
- `SwipeRow` uses pointer events with a threshold and keyboard alternative; no swipe-only action.
- `PullToRefresh` is opt-in per list and disabled on desktop.
- `Toast` is queued with a max visible count; errors include a request id but no internals.

## Motion

- Tokens: `--ease-out`, durations, spring config; Framer Motion variants live in `motion.ts`.
- Stagger list items max 8, 35 ms; charts draw in once; number color flash 300 ms.
- `useReducedMotion` short-circuits transforms/opacity where it does not convey state.
- No animation blocks input; hover/press states are instant enough on touch.

## RTL and numbers

- Use `margin-inline`, `padding-inline`, `inset-inline`, `text-align: start/end`.
- Mirror chevrons/back arrows; do not mirror charts, clocks or plus/minus.
- `formatMoney/formatPercent/formatPrice` use `Intl.NumberFormat` with the user's locale and
  explicit currency/unit; tabular numerals always.
- Persian digits are a setting; defaults to locale-appropriate.

## States and accessibility

- `StateView` renders loading (skeleton), empty, error, offline, maintenance, forbidden.
- Focus rings use the accent token; skip links in the shell; sheets trap focus and restore it.
- Touch targets >= 44 px; charts have a table/text alternative for screen readers.
- Contrast is checked in CI with axe/Storybook snapshots and manually on real devices.

## Charts

- TradingView Lightweight Charts for price/equity; recharts only for simple distributions.
- Lazy-load the chart chunk; show a shaped skeleton while loading.
- Equity: area + line, drawdown underlay, period toggle, crosshair with haptic tick.
- Price: candles, entry/exit markers, SL/TP lines, optional session/news markers.
- Colorblind-safe palette toggle swaps series colors while keeping P/L semantics.

## Review gate

1. Build `/design` with every component and state.
2. Capture dark/light x fa/en at 360/430 px into `docs/design/`.
3. Run axe, keyboard, screen-reader and reduced-motion checks.
4. Review against SRS 16.8/27 and record sign-off before feature screens.
5. Every later screen adds its own screenshots to the same folder.

## Testing

- Unit: formatters, theme mapping, RTL class helpers, AnimatedNumber, StateView.
- Visual: snapshots for components in the 2x2 matrix; no brittle full-page snapshots.
- A11y: axe in component tests + Playwright keyboard flow.
- Performance: bundle analyzer, lazy chart check, FCR trace.

## Risks

- Tailwind token drift: lint rule/check for hex values in components.
- Persian font size/line-height: test at 360 px and with dynamic text scaling.
- Chart bundle size: lazy-load and measure; do not import the whole library in the shell.
- Over-componentizing: build only the SRS set; no generic design-system project.
