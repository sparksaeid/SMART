# Feature Specification: Foundations

**Feature**: `001-foundations`
**Phase**: P1
**Status**: Planned
**Source**: SRS 4, 5, 6, 8.1, 8.12, 8.13, 8.14, 8.15, 16, 20, 21, 22, 25
**Input**: Minimum product foundation: authenticated multi-user shell, consent, bilingual design
system, bot entry point and operating baseline.

## Why

Every later feature needs one identity model, one tenant-safe data layer, one design system and
one deployable shell. Building these first prevents auth, i18n and UI from being retrofitted.

## User stories

### US-1: Open the app safely (P1)

A Telegram user opens the bot, taps "Open app", sees the risk disclosure, accepts it and lands
on a personalized home screen. The server trusts only verified Telegram data.

**Independent test**: A fresh Telegram user can complete consent and see the home shell; a forged
`initData` or an expired one is rejected.

### US-2: Use the product in my language (P1)

A Persian or English user can switch language at runtime; the layout flips RTL/LTR correctly and
the choice persists.

**Independent test**: Switch fa/en on every foundation screen at 360 px and 430 px; no clipped
text, mirrored icons or wrong number direction.

### US-3: See a premium, consistent shell (P1)

The user sees the Smart tokens, typography, components, tab bar, empty states and motion defined
by the SRS, not a generic template.

**Independent test**: The `/design` route renders every base component in dark/light x fa/en and
passes the SRS 16 anti-slop checklist.

### US-4: Control my account basics (P1)

The user can set language, timezone, theme, haptics and notification preferences, view the app
version, and request export or deletion of their data.

**Independent test**: Settings persist, notification toggles affect delivery, and export/delete
requests are audited and tenant-scoped.

## Requirements

### Identity, consent and session

- **FR-001**: The bot MUST greet `/start` users in their Telegram language and offer an "Open app"
  button.
- **FR-002**: The API MUST verify Telegram `initData` server-side on every session start and issue
  a 15-minute JWT; `auth_date` older than 24 h MUST be rejected.
- **FR-003**: First launch MUST show language choice, a versioned Risk Disclosure & Consent and a
  short three-step intro before the home screen.
- **FR-004**: Language (fa/en) MUST switch at runtime, persist and flip the layout correctly.
- **FR-110**: A blocking, versioned risk disclosure MUST require scroll-to-end, an explicit
  checkbox and a button; consent timestamp, text hash and language MUST be stored.
- **FR-111**: Disclosure text MUST live in versioned content files; a version bump MUST require
  re-consent.
- **SEC-001**: Telegram `initData` MUST be verified with HMAC-SHA256, constant-time comparison and
  a freshness check; client-supplied user IDs MUST NOT be trusted.
- **SEC-005**: Every user-owned query MUST be tenant-scoped in the repository layer, with IDOR
  tests for every endpoint.
- **SEC-006**: Every boundary MUST validate input; CSP, CORS, secure headers and HTTPS-only
  behaviour MUST be configured.
- **SEC-007**: Auth, account validation and backtest submission MUST be rate-limited; credential
  brute force MUST be locked out.
- **SEC-010**: Login, consent, account changes, live enablement, settings changes and admin
  actions MUST produce an append-only audit record.
- **SEC-011**: Users MUST be able to export and delete their data; deletion MUST purge credentials
  and provider connections.

### Shell, design and settings

- **FR-120**: Notification types MUST include backtest finished/failed, position opened/closed,
  risk triggered, instance paused/stopped, connection lost/restored, news protection, new strategy
  version and admin broadcast.
- **FR-121**: Per-type notification preferences and quiet hours MUST be configurable; messages
  MUST be localized with deep links into the Mini App.
- **FR-130**: Home MUST show the account switcher, equity card, active instances, open positions
  preview, next high-impact news, quick actions and recent notifications.
- **FR-131**: Every empty state MUST be designed (icon, one-line title, helper, one CTA), never
  blank.
- **FR-140**: Settings MUST include language, timezone, theme (Auto/Dark/Light), haptics, number
  format, notification preferences, data export, and delete account/data with confirmation.
- **FR-141**: About MUST show version, docs/support links and legal text.
- **NFR-003**: The API MUST be stateless and horizontally scalable; no singleton assumptions.
- **NFR-004**: Structured JSON logs MUST carry request/user/instance ids; `/healthz` and `/readyz`
  MUST exist.
- **NFR-007**: Ruff, mypy strict, eslint, tsc strict and prettier MUST pass in CI; files and
  functions MUST respect the size limits.
- **NFR-009**: No hard-coded UI strings; `fa.json` and `en.json` key parity MUST be checked in CI.
- **NFR-010**: Store UTC, display in the user's IANA timezone; the engine clock is explicit.
- **UX-001..UX-005**: Tokens, typography, base components, navigation and RTL rules are defined in
  the cross-cutting design-system contract and MUST be built before feature screens.

## Acceptance scenarios

1. **Given** a valid Telegram user, **When** they open the Mini App, **Then** `initData` is
   verified, a JWT is issued, consent is required once per text version, and Home renders.
2. **Given** a forged or older-than-24 h `initData`, **When** auth is attempted, **Then** the API
   returns 401 with a stable error code and no user is created.
3. **Given** a Persian user, **When** they switch to English and back, **Then** the layout,
   direction, fonts and digits follow the selected locale and persist after reload.
4. **Given** a user on the free plan, **When** they open Settings, **Then** all controls work,
   destructive actions require confirmation, and export/delete requests are audited.
5. **Given** a component review, **When** `/design` is opened in dark/light x fa/en, **Then**
   every base component and state is present and matches the SRS visual identity.

## Success criteria

- A new user completes consent in under 60 seconds and reaches Home.
- 100 % of API endpoints reject a cross-tenant resource id in the IDOR suite.
- No secret appears in logs, errors or CI artifacts (automated scrubber test).
- The initial Mini App bundle is < 250 KB gzip; first contentful render < 1.5 s on 4G.
- fa/en key parity is 100 %; no hard-coded UI string is found by the linter.

## Out of scope

Accounts, strategies, backtests, paper/live trading, news and admin screens (later features). The
Home cards for those domains render designed empty states until their data exists.

## Assumptions and dependencies

- Telegram bot token is provided in ignored `.env`; `getMe` verified the bot on 2026-12-05. The
  owner's numeric Telegram ID is still needed for `ADMIN_TELEGRAM_IDS` (Q12).
- The owner supplies the domain before deployment (Q7); local development uses localhost.
- The design-system review gate (SRS 16.8) must pass before feature screens are built.
