# ADR-0004: Frontend stack, design tokens and Mini App shell

- Status: Accepted
- Date: 2026-12-04
- Requirements: SRS 5, 16; UX-001..UX-020; NFR-007, NFR-009

## Context

The Mini App is the primary product surface and must feel like a premium fintech app in both
Persian/RTL and English/LTR, dark and light, inside Telegram's webview on mid-range phones.

## Decision

- React 18 + TypeScript strict, Vite, React Router.
- TailwindCSS 3.4 configured from CSS custom properties; the SRS palette, spacing, radii,
  typography and motion tokens are the only source of visual values.
- Framer Motion for purposeful motion, respecting `prefers-reduced-motion`.
- TanStack Query for server state, Zustand for local UI state, Zod for runtime schemas.
- react-i18next with namespaced `fa.json`/`en.json`; no hard-coded strings; logical CSS
  properties for RTL; tabular numerals for money.
- TradingView Lightweight Charts for price/equity charts, lazy-loaded; recharts for simple
  distributions/heatmaps.
- Lucide icons at 1.75 stroke; no emoji icons.
- Vitest + Testing Library + Playwright; visual snapshots for design-system components.
- The `/design` route is built in P1 and reviewed in dark/light x fa/en before feature screens.

## Consequences

- The design system is a product dependency, not a styling afterthought.
- Bundle budgets require route-level code splitting and lazy chart loading.
- Tailwind 3.4 is chosen for stability with the token layer; a later v4 migration needs an ADR.
- Telegram theme "Auto" maps only safe background/text values; the SRS palette remains the base.

## Alternatives considered

- A component library (MUI/shadcn defaults): rejected as the default look; a headless primitive
  may be used later only with full token styling.
- CSS-in-JS: rejected for runtime cost and bundle size.
- No Tailwind, hand-written CSS: rejected for velocity and consistency at this scale.
