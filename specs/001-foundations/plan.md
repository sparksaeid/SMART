# Implementation Plan: Foundations

**Feature**: `001-foundations`
**Status**: Planned
**Constitution**: principles I, IV, VI, VII

## Technical context

- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL 16, Redis 7.
- React 18 + TypeScript strict, Vite, TailwindCSS tokens, Framer Motion, TanStack Query, Zustand,
  React Router, react-i18next, Zod.
- aiogram 3 bot with `/start`, `/app`, `/help`; menu button opens the Mini App.
- uv workspace, hatchling packages, pytest, ruff, mypy strict, Vitest, Playwright.

## Architecture

```
apps/bot ── deep link ──► apps/web (Telegram Mini App)
                              │ initData
                              ▼
apps/api ── verify HMAC ── issue JWT ── repositories (tenant scoped)
   │                                        │
   └── PostgreSQL (users, consents, settings, notifications, audit)
   └── Redis (rate limits, notification queue)
```

- `packages/core` owns settings, structured logging, secret scrubbing, crypto primitives, error
  types and the UTC/timezone helpers.
- API routers stay thin: validate -> use case -> repository. No SQL in routers.
- Auth dependency resolves the JWT to a `CurrentUser`; every repository method requires the
  tenant context.
- The bot sends notifications through a small API/internal client, never by reading the database.

## Data model (initial)

- `users`: UUID v7, telegram_id unique, username, language, timezone, theme, role, status, plan,
  created_at, updated_at, deleted_at.
- `consents`: user_id, kind, version, text_hash, language, accepted_at.
- `user_settings`: user_id, notification prefs JSONB, haptics, number_format, quiet_hours.
- `notifications`: user_id, type, payload JSONB, delivered_at, read_at.
- `audit_log`: actor_id, action, entity, entity_id, diff JSONB (redacted), request_id, ip, ua,
  created_at.

All user tables carry `user_id`; migrations are reversible. UUID v7 is generated in the app
(`uuid6`-style helper or a small local implementation) and stored as UUID.

## API surface (initial)

- `POST /api/v1/auth/telegram` -> verify initData, upsert user, return JWT + user.
- `GET /api/v1/me`, `PATCH /api/v1/me` -> profile, language, timezone, theme.
- `GET/POST /api/v1/consent` -> current text version and acceptance.
- `GET/PATCH /api/v1/settings` -> notification prefs, haptics, number format.
- `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`.
- `POST /api/v1/me/export`, `DELETE /api/v1/me` -> async export/delete requests.
- `GET /healthz`, `GET /readyz`, `GET /metrics` (optional).

Error envelope: `{"error":{"code","message","details","request_id"}}`.

The consent API is T-001-05; the first-launch UI is split into T-001-05b and starts only
after the design-system review gate (T-001-07) and the Mini App shell (T-001-09).

## Frontend structure

```
apps/web/src/
  app/            router, providers, telegram bootstrap
  design/         tokens.css, primitives, /design showcase
  features/
    auth/         initData, consent, intro
    home/         shell + empty states
    settings/     profile, language, theme, notifications, data
  lib/            api client, zod schemas, i18n, format, haptics
  locales/        fa.json, en.json
```

- Route-level code splitting; charts are not imported in P1.
- Tailwind reads CSS variables from `tokens.css`; no raw hex values in components.
- `SchemaForm` is not built here; the base controls it needs are built in `design/`.
- The `/design` route is dev/admin-only and produces screenshots for `docs/design/`.

## Security

- HMAC key derived per Telegram docs; constant-time compare; reject future/old `auth_date`.
- JWT HS256 with `JWT_SECRET`, short TTL, `sub`, `jti`, `iat`, `exp`; refresh re-validates
  initData.
- CORS allowlist from `WEB_ORIGIN`; secure headers at Caddy; CSP compatible with Telegram.
- Rate limits: auth 10/min/IP, general 120/min/user, stricter on writes.
- Secret scrubbing is installed on structlog, exception handlers and Sentry before launch.

## Testing strategy

- Unit: initData signer/verifier, JWT, timezone conversion, consent versioning, settings.
- Integration: auth -> JWT -> `/me`; IDOR matrix; export/delete queue.
- Frontend: component tests, a11y checks, `/design` visual snapshots, RTL layout tests.
- E2E smoke: `/start` deep link -> consent -> home -> settings -> language switch.
- No real Telegram network calls in tests; use signed fixtures.

## Delivery order

1. Tooling/config/logging + DB/migrations.
2. Auth + tenant repositories + audit.
3. i18n + design tokens/components + `/design`.
4. Mini App shell + bot entry.
5. Settings/notifications/export/delete.
6. Hardening gates and evidence.

## Risks

- Telegram webview CSP quirks: test inside the real client before closing UX-020.
- Persian font loading: self-host Vazirmatn, preload, verify FOIT/FOUT.
- TZ/DST bugs: use `zoneinfo`, test transitions.
- Time pressure to skip the design gate: the gate is mandatory.

## ADRs

- 0001 modular monolith, 0002 Spec Kit layout, 0003 security baseline, 0004 frontend stack.
