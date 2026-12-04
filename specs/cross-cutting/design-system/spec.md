# Cross-Cutting Specification: Design System and UX

**Feature**: `cross-cutting/design-system`
**Status**: Planned
**Source**: SRS 16, 27; UX-001..UX-020
**Input**: The visual language, component library, motion, RTL, states, charts, accessibility and
review gate that every screen must use.

## Why

The SRS makes UI/UX a first-class requirement. A tokenized, reviewed design system prevents the
"AI-generated admin template" failure and keeps fa/en, dark/light and motion consistent.

## User stories

### US-1: Feel like a premium fintech app (P1)

The user sees deep neutral surfaces, one electric-blue accent, disciplined green/red semantics,
Inter/Vazirmatn typography and precise spacing on every screen.

**Independent test**: `/design` renders every token/component in dark/light x fa/en and passes the
SRS 16.8/27 checklist.

### US-2: Move with purpose (P1)

Screens, sheets, numbers and charts animate with the specified durations/easings; reduced motion is
respected and interaction is never blocked.

**Independent test**: Motion tokens are used (no ad-hoc values); reduced-motion disables non-
essential animation; 60 fps on a mid-range profile.

### US-3: Work in my language and context (P1)

RTL/LTR layouts, mirrored icons, tabular numbers, locale digits, 44 px targets, AA contrast and
screen-reader labels work across every component.

**Independent test**: The component matrix passes axe and manual keyboard/screen-reader checks in
both directions and themes.

### US-4: Never see an undesigned state (P2)

Every list/card/screen has a shaped skeleton, a designed empty state, an error/offline state and a
maintenance state where relevant.

**Independent test**: A state matrix page renders every state with no blank screen or spinner-only
view.

## Requirements

- **UX-001**: Tokens MUST cover color surfaces/text/accent/positive/negative/warning/info/chart,
  spacing 4-pt, radii, elevation, blur, motion, z-index; dark is the hero, light is polished.
- **UX-002**: Typography MUST use Inter + Vazirmatn, the SRS scale/weights, tabular numerals for all
  financial values, and locale-appropriate digits.
- **UX-003**: A reusable component set (Button, IconButton, Card, ListRow, Sheet, Modal, Toast,
  Tabs, Switch, Slider, NumberStepper, Select, Chip, Badge, Skeleton, EmptyState, AnimatedNumber,
  Sparkline, ProgressRing, Heatmap, Timeline, ChartContainer, SchemaForm, Banner, PullToRefresh,
  SwipeRow) MUST exist before feature screens.
- **UX-004**: Bottom navigation MUST have 5 tabs (Home, Positions, Strategies, Backtest, More),
  Telegram MainButton/BackButton integration and deep-link support.
- **UX-005**: All layout MUST use logical CSS properties; directional icons mirror; numbers stay
  LTR inside RTL; fonts/digits switch per locale.
- **UX-006**: Motion MUST follow the SRS tokens (tap 120 ms, small 200 ms, screen 300 ms, sheet
  spring 380/32, stagger 35 ms max 8) and respect `prefers-reduced-motion`.
- **UX-007**: Skeletons MUST be shaped like final content; no full-screen spinner.
- **UX-008**: Empty states MUST have a 96 px line icon, one-line title, helper and one primary CTA.
- **UX-009**: Error/offline/maintenance states MUST be designed, explain recovery and never leak
  internals.
- **UX-010**: Bottom sheets MUST have a drag handle 36x4, 28 top radius, 16 padding and a pinned
  primary action; modals are reserved for blocking decisions.
- **UX-011**: Forms MUST use the flat SchemaForm rhythm, inline validation, dirty state, reset,
  search and a diff chip; destructive/live actions require deliberate confirmation (UX-017).
- **UX-012**: Charts MUST use tokens, draw-in, crosshair, SL/TP/markers, colorblind-safe option and
  lazy loading; equity has a drawdown underlay and period toggle.
- **UX-013**: Accessibility MUST meet WCAG AA contrast, 44 px targets, keyboard/focus order,
  screen-reader labels and no color-only meaning.
- **UX-014**: Performance budgets: FCR < 1.5 s on 4G; initial JS < 250 KB gzip; route splitting and
  lazy charts; target 60 fps on mid-range phones.
- **UX-015**: Telegram haptics MUST fire on key actions (tap/impact/success/warning/error) and be
  disableable in settings; MainButton/BackButton must follow the theme.
- **UX-016**: Money/percent/price formatting MUST include unit/currency, consistent decimals,
  +/− and an icon/sign (not color alone), locale-aware digits.
- **UX-017**: Live start, emergency stop and destructive actions MUST use hold-to-confirm or an
  explicit confirmation sheet with the target/impact summarized.
- **UX-018**: Copy MUST be short, human and localized; jargon has a tooltip/glossary; no lorem or
  fake data.
- **UX-019**: The admin panel MUST reuse the design system in a desktop-first, dense but calm
  layout at 1024/1440 px.
- **UX-020**: `/design` and key screens MUST be reviewed in dark/light x fa/en at 360/430 px, with
  screenshots in `docs/design/`, before feature screens are accepted.

## Acceptance scenarios

1. **Given** the token file, **When** a component uses a raw hex/px outside tokens, **Then** the
   lint/review fails.
2. **Given** the `/design` route, **When** it is opened in dark/light x fa/en, **Then** every
   component, state and chart sample is present and matches SRS 16.8.
3. **Given** reduced motion, **When** any screen/sheet opens, **Then** non-essential motion is
   disabled and functionality is unchanged.
4. **Given** a 360 px RTL phone, **When** the user edits a form and opens a sheet, **Then** nothing
   clips, icons mirror correctly and numbers remain readable.
5. **Given** an empty/error/offline fixture, **When** a screen loads, **Then** the designed state
   appears with a recovery action.

## Success criteria

- 100 % of visual values come from tokens (automated check for hex in components).
- The component matrix passes axe with zero critical issues.
- Bundle/FCR budgets are met on the defined profile.
- Every screen has loading/empty/error states and fa/en/RTL screenshots.
- The SRS 27 anti-slop checklist passes in review.

## Out of scope

Brand illustration beyond the defined mark, marketing site, desktop-native app, custom icon set
beyond Lucide + the wordmark. A headless primitive library may be adopted only with full token
styling and an ADR.

## Assumptions and dependencies

- P1 frontend scaffold and i18n exist; the `/design` route is the first UI deliverable.
- Fonts are self-hosted (no CDN) and licensed for use.
- Telegram webview quirks are tested on a real device before sign-off.
