# Tasks: Design System and UX

**Feature**: `cross-cutting/design-system`
**Status**: Planned
**Rule**: `/design` must pass before feature screens are accepted.

### T-DS-01 - Create tokens and themes
- **Goal**: SRS 16.8 color/spacing/radii/elevation/motion/z-index tokens for dark/light/auto.
- **Files**: `apps/web/src/design/{tokens.css,theme.ts}`, `apps/web/tailwind.config.ts`.
- **Acceptance**: no raw hex in components; Telegram auto mapping respects AA; theme persists.
- **Test**: `apps/web/src/design/theme.test.ts`
- **Requirements**: UX-001, UX-015
- **Depends**: T-001-07

### T-DS-02 - Add typography and number formatting
- **Goal**: Inter/Vazirmatn, SRS scale, tabular numerals, locale money/percent/price formatting.
- **Files**: `apps/web/src/design/typography.css`, `apps/web/src/lib/format.ts`.
- **Acceptance**: fa/en texts and digits render correctly; money always shows unit/sign.
- **Test**: `apps/web/src/lib/format.test.ts`
- **Requirements**: UX-002, UX-016
- **Depends**: T-DS-01, T-001-06

### T-DS-03 - Build the primitive component set
- **Goal**: Button, Card, ListRow, Tabs, Switch, Slider, Stepper, Select, Chip, Badge, Toast.
- **Files**: `apps/web/src/design/primitives/*`.
- **Acceptance**: every component has states, variants, focus/disabled and a11y labels.
- **Test**: `apps/web/src/design/primitives/*.test.tsx`
- **Requirements**: UX-003
- **Depends**: T-DS-01, T-DS-02

### T-DS-04 - Build the navigation shell and tab bar
- **Goal**: 5-tab bar, header/large title, Telegram buttons and deep links.
- **Files**: `apps/web/src/app/{Shell,TabBar,Header}.tsx`.
- **Acceptance**: tabs/deep links work; active state is accent; back behavior is correct.
- **Test**: `apps/web/src/app/shell.test.tsx`
- **Requirements**: UX-004, FR-130
- **Depends**: T-DS-03

### T-DS-05 - Implement RTL/LTR layout rules
- **Goal**: Logical properties, mirrored icons, LTR numbers and locale fonts.
- **Files**: `apps/web/src/design/rtl.css`, `apps/web/src/lib/direction.ts`.
- **Acceptance**: a 2x2 matrix has no clipping/mirroring bugs at 360/430 px.
- **Test**: `apps/web/src/design/rtl.test.tsx`, Playwright screenshots
- **Requirements**: UX-005, FR-004
- **Depends**: T-DS-02, T-001-06

### T-DS-06 - Add motion tokens and reduced motion
- **Goal**: Motion variants, sheet spring, stagger and reduced-motion behavior.
- **Files**: `apps/web/src/design/motion.ts`.
- **Acceptance**: no ad-hoc durations; reduced motion disables non-essential animation.
- **Test**: `apps/web/src/design/motion.test.tsx`
- **Requirements**: UX-006
- **Depends**: T-DS-01

### T-DS-07 - Build skeleton, empty and error/offline states
- **Goal**: Shaped skeletons, empty states with CTA, error/offline/maintenance views.
- **Files**: `apps/web/src/design/{Skeleton,EmptyState,StateView}.tsx`.
- **Acceptance**: every state renders by fixture; no spinner-only screen; recovery actions work.
- **Test**: `apps/web/src/design/states.test.tsx`
- **Requirements**: UX-007, UX-008, UX-009
- **Depends**: T-DS-03

### T-DS-08 - Build sheets, modals and swipe rows
- **Goal**: Bottom sheet with drag handle/spring, modal decisions, swipe rows with keyboard access.
- **Files**: `apps/web/src/design/{Sheet,Modal,SwipeRow}.tsx`.
- **Acceptance**: focus trap/restore, dismiss, keyboard alternative and 44 px targets pass.
- **Test**: `apps/web/src/design/sheets.test.tsx`
- **Requirements**: UX-010
- **Depends**: T-DS-06, T-DS-03

### T-DS-09 - Build form controls and confirmation patterns
- **Goal**: Field registry, inline errors, diff chip, hold-to-confirm/destructive sheet.
- **Files**: `apps/web/src/design/{Field,ConfirmSheet,Segmented}.tsx`.
- **Acceptance**: every widget validates inline; destructive actions require confirmation.
- **Test**: `apps/web/src/design/forms.test.tsx`
- **Requirements**: UX-011, UX-017
- **Depends**: T-DS-03, T-DS-08

### T-DS-10 - Build charts and the Heatmap
- **Goal**: ChartContainer, Sparkline, Equity/Price chart, Heatmap, R distribution.
- **Files**: `apps/web/src/design/charts/*`.
- **Acceptance**: tokens, draw-in, crosshair, SL/TP/markers, colorblind toggle and lazy loading.
- **Test**: `apps/web/src/design/charts/*.test.tsx`
- **Requirements**: UX-012
- **Depends**: T-DS-01, T-DS-06

### T-DS-11 - Add accessibility and copy standards
- **Goal**: AA contrast, focus order, labels, chart alternatives, glossary/tooltip copy.
- **Files**: `apps/web/src/design/a11y.css`, `apps/web/src/lib/copy.ts`.
- **Acceptance**: axe zero critical; keyboard flow passes; jargon has a tooltip.
- **Test**: `apps/web/e2e/a11y.spec.ts`
- **Requirements**: UX-013, UX-018
- **Depends**: T-DS-03, T-DS-07

### T-DS-12 - Enforce performance budgets
- **Goal**: Route splitting, lazy charts and a bundle/FCR budget check in CI.
- **Files**: `apps/web/vite.config.ts`, `scripts/check_web_budget.py`.
- **Acceptance**: initial JS < 250 KB gzip; a regression fails CI.
- **Test**: `npm run build`, budget script
- **Requirements**: UX-014
- **Depends**: T-DS-10

### T-DS-13 - Integrate Telegram haptics and theme
- **Goal**: Haptic helpers and safe Telegram theme mapping with a settings toggle.
- **Files**: `apps/web/src/lib/haptics.ts`, `apps/web/src/design/theme.ts`.
- **Acceptance**: key actions fire haptics; disabling works; auto theme keeps AA.
- **Test**: `apps/web/src/lib/haptics.test.ts`
- **Requirements**: UX-015, FR-140
- **Depends**: T-DS-01

### T-DS-14 - Build `/design` and pass the review gate
- **Goal**: Showcase every component/state in 2x2, screenshots and admin desktop layout.
- **Files**: `apps/web/src/design/DesignRoute.tsx`, `docs/design/*`, `docs/verification/design.md`.
- **Acceptance**: SRS 16.8/27 checklist passes; screenshots stored; admin layout at 1024/1440.
- **Test**: visual snapshots + manual review
- **Requirements**: UX-019, UX-020
- **Depends**: T-DS-03, T-DS-05, T-DS-07, T-DS-08, T-DS-09, T-DS-10, T-DS-11, T-DS-12, T-DS-13
