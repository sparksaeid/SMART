# Tasks: Foundations

**Feature**: `001-foundations`
**Status**: Planned
**Rule**: one task at a time, <= ~1 hour, <= ~5 files. Tick only with evidence.

### T-001-01 - Bootstrap settings, logging and error envelope
- **Status**: done 2026-12-04
- **Goal**: Typed settings, JSON logging, request ids and the standard error envelope.
- **Files**: `packages/core/src/smart_core/{config,logging,errors}.py`, `tests/unit/test_core.py`.
- **Acceptance**: missing required secrets fail fast; logs are JSON; errors use the SRS envelope.
- **Test**: `tests/unit/test_core.py`
- **Requirements**: NFR-004, NFR-007, SEC-003
- **Depends**: none

### T-001-02 - Add database session, base model and Alembic
- **Status**: done 2026-12-05
- **Goal**: Async engine/session, naming conventions and the first reversible migration.
- **Files**: `packages/core/src/smart_core/db.py`, `apps/api/src/smart_api/db.py`, `migrations/`.
- **Acceptance**: `alembic upgrade head` and `downgrade base` both pass on disposable Postgres.
- **Test**: `tests/integration/test_migrations.py`
- **Requirements**: NFR-007, SEC-005
- **Depends**: T-001-01

### T-001-03 - Implement Telegram initData verification and JWT
- **Status**: done 2026-12-05
- **Goal**: Verify signed initData, reject stale/forged data, upsert the user, issue JWT.
- **Files**: `apps/api/src/smart_api/auth/{telegram,jwt}.py`, `apps/api/src/smart_api/routers/auth.py`.
- **Acceptance**: valid fixture gets a 15-min token; tampered/old data gets 401; no user is created.
- **Test**: `tests/unit/test_auth.py`, `tests/integration/test_auth_api.py`
- **Requirements**: FR-002, SEC-001, SEC-007
- **Depends**: T-001-02

### T-001-04 - Add tenant-scoped repositories and IDOR matrix
- **Status**: done 2026-12-05
- **Goal**: Every repository requires a tenant context; prove cross-tenant denial.
- **Files**: `apps/api/src/smart_api/repositories/base.py`, `tests/security/test_tenant_isolation.py`.
- **Acceptance**: a user cannot read/update another user's row through any endpoint.
- **Test**: `tests/security/test_tenant_isolation.py`
- **Requirements**: SEC-005, NFR-003
- **Depends**: T-001-03

### T-001-05 - Add the versioned consent API
- **Status**: backend done 2026-12-05; UI split to T-001-05b
- **Goal**: Persist versioned risk-disclosure acceptance and expose `/consent`; `/me` already exists.
- **Files**: `apps/api/src/smart_api/content/*`, `models/consent.py`, `repositories/consents.py`, `routers/consent.py`, migration.
- **Acceptance**: the API returns the current fa/en text and hash, accepts a matching version/hash idempotently, rejects stale text with 409, and never shows another user's consent.
- **Test**: `tests/unit/test_consent_content.py`, `tests/integration/test_consent_api.py`
- **Requirements**: FR-001, FR-003, FR-110, FR-111, SEC-010
- **Depends**: T-001-03, T-001-04

### T-001-05b - Build the first-launch consent UI
- **Status**: done 2026-12-05
- **Goal**: Language choice, versioned risk disclosure, three-step intro and accept flow in the Mini App.
- **Files**: `apps/web/src/features/auth/*`, `apps/web/src/lib/api.ts`, `apps/web/src/app/router.tsx`, locale files.
- **Acceptance**: first launch shows language, disclosure and intro; accept calls `/consent`; a reload skips consent when the current version is accepted; fa/RTL and en/LTR both pass.
- **Test**: `apps/web/src/features/auth/auth.test.tsx`
- **Requirements**: FR-003, FR-110, FR-111, UX-011, UX-017
- **Depends**: T-001-05, T-001-07, T-001-09

### T-001-06 - Add i18n bootstrap and RTL shell
- **Status**: done 2026-12-05
- **Goal**: react-i18next with fa/en, logical CSS properties, persisted language and a minimal Vite/React foundation.
- **Files**: `apps/web/{package.json,vite.config.ts,tsconfig.json}`, `apps/web/src/lib/{i18n,format}.ts`, `apps/web/src/locales/*`, `apps/web/src/app/*`, `scripts/check_i18n_keys.py`.
- **Acceptance**: runtime switch flips direction, fonts and numbers; keys match; the app builds and tests pass.
- **Test**: `apps/web/src/app/i18n.test.tsx`, `apps/web/src/lib/format.test.ts`, `scripts/check_i18n_keys.py`
- **Requirements**: FR-004, NFR-009
- **Depends**: T-001-01

### T-001-07 - Build design tokens and base components
- **Status**: done 2026-12-05; visual screenshot matrix remains in T-DS-14
- **Goal**: SRS 16.8 tokens, typography, dark/light themes and the primitive component set.
- **Files**: `apps/web/src/design/tokens.css`, `apps/web/src/design/primitives/*`, `apps/web/src/design/DesignRoute.tsx`, `apps/web/tailwind.config.ts`, `apps/web/src/styles/tailwind.css`.
- **Acceptance**: every base component renders in dark/light x fa/en at 360/430 px.
- **Test**: `apps/web/src/design/DesignRoute.test.tsx`, `apps/web/src/app/i18n.test.tsx`, `docs/design/README.md`
- **Requirements**: UX-001, UX-002, UX-003, UX-005
- **Depends**: T-001-06

### T-001-08 - Add motion, skeletons and state components
- **Status**: done 2026-12-05
- **Goal**: Motion tokens, skeletons, empty/error/offline states and reduced-motion support.
- **Files**: `apps/web/src/design/{motion.ts,Skeleton.tsx,EmptyState.tsx,StateView.tsx}`, `apps/web/src/design/states.test.tsx`, `apps/web/src/design/DesignRoute.tsx`.
- **Acceptance**: reduced-motion disables non-essential animation; all states are designed.
- **Test**: `apps/web/src/design/states.test.tsx`
- **Requirements**: UX-006, UX-007, UX-008, UX-009
- **Depends**: T-001-07

### T-001-09 - Build the Mini App shell and tab bar
- **Status**: done 2026-12-05
- **Goal**: Router, 5-tab navigation, Telegram MainButton/BackButton, deep-link params.
- **Files**: `apps/web/src/app/{router.tsx,Shell.tsx,TabBar.tsx,pages/*}`, `apps/web/src/lib/telegram.ts`.
- **Acceptance**: all tabs render; deep links land on the right route; back button works.
- **Test**: `apps/web/src/app/shell.test.tsx`, `apps/web/src/app/i18n.test.tsx`
- **Requirements**: FR-130, FR-131, UX-004
- **Depends**: T-001-07

### T-001-10 - Wire the Telegram bot entry point
- **Status**: done 2026-12-05
- **Goal**: `/start`, `/app`, `/help`, localized greeting, menu button and deep links.
- **Files**: `apps/bot/src/smart_bot/{main,handlers,keyboards,i18n}.py`, `apps/bot/pyproject.toml`.
- **Acceptance**: a signed test update gets a localized reply with a `startapp` button.
- **Test**: `tests/integration/test_bot_start.py`
- **Requirements**: FR-001, FR-121
- **Depends**: T-001-01

### T-001-11 - Add notification center and preferences
- **Status**: done 2026-12-05
- **Goal**: Store notifications, list/read them, and per-type/quiet-hour preferences.
- **Files**: `apps/api/src/smart_api/{models/notification.py,models/user_settings.py,notifications/*,repositories/notifications.py,repositories/settings.py,routers/notifications.py,schemas/notifications.py}`, `migrations/versions/77ed6578976e_*`, `apps/web/src/features/notifications/*`, `apps/web/src/app/{Shell.tsx,router.tsx}`, locale files.
- **Acceptance**: toggling a type suppresses delivery; quiet hours delay non-critical messages.
- **Test**: `tests/unit/test_notifications.py`, `tests/integration/test_notifications_api.py`, `apps/web/src/features/notifications/notifications.test.tsx`
- **Requirements**: FR-120, FR-121, FR-140
- **Depends**: T-001-05

### T-001-12 - Add settings, export and delete-account flow
- **Status**: done 2026-12-05
- **Goal**: Language/timezone/theme/haptics/number format, export and deletion requests.
- **Files**: `apps/api/src/smart_api/{routers/settings.py,routers/me.py,schemas/settings.py,services/account.py,models/user_settings.py}`, `migrations/versions/1c69d7d8deae_*`, `apps/web/src/features/settings/*`, `apps/web/src/lib/{theme,haptics,numberFormat}.ts`, locale files.
- **Acceptance**: settings persist; export is tenant-scoped; deletion purges credentials later.
- **Test**: `tests/integration/test_settings_api.py`, `apps/web/src/features/settings/settings.test.tsx`
- **Requirements**: FR-140, FR-141, SEC-011
- **Depends**: T-001-05

### T-001-13 - Add audit log and secret scrubbing
- **Status**: done 2026-12-05
- **Goal**: Append-only redacted audit entries and a scrubber tested against every secret type.
- **Files**: `packages/core/src/smart_core/{scrub.py,logging.py}`, `apps/api/src/smart_api/{audit.py,models/audit.py}`, `migrations/versions/84c5cd579073_*`, auth/consent/settings/me routers.
- **Acceptance**: tokens/passwords/initData/JWT/keys never appear in logs or error responses.
- **Test**: `tests/security/test_log_scrubbing.py`, `tests/integration/test_audit.py`
- **Requirements**: SEC-003, SEC-010
- **Depends**: T-001-04

### T-001-14 - Add rate limits, headers and the P1 evidence gate
- **Status**: done 2026-12-05
- **Goal**: Redis-backed limits, CORS/security headers and a recorded P1 walkthrough.
- **Files**: `apps/api/src/smart_api/middleware/*`, `apps/api/src/smart_api/main.py`, `packages/core/src/smart_core/config.py`, `.env.example`, `compose.yaml`, `docs/verification/p1.md`.
- **Acceptance**: limits return 429 with Retry-After; headers pass a scan; evidence is recorded.
- **Test**: `tests/integration/test_rate_limits.py`
- **Requirements**: SEC-006, SEC-007, NFR-004
- **Depends**: T-001-09, T-001-11, T-001-12, T-001-13
