# apps/web

React 18 + TypeScript strict Mini App foundation, built with Vite.

## Commands

```powershell
npm install
npm run dev
npm run lint
npm run typecheck
npm run test
npm run build
npm run format:check
```

## Current scope

- i18n bootstrap (fa/en), runtime language switch, persisted preference
- RTL/LTR direction flip and locale-aware number/date formatting
- SRS design tokens, Tailwind mapping, self-hosted Inter/Vazirmatn, dark/light themes
- Base primitives and a `/design` showcase route
- Motion tokens, shaped skeletons, empty/error/offline states and reduced-motion support
- React Router shell with five tabs, deep links, Telegram BackButton/haptics and designed empty pages
- Telegram auth gate, three-step first launch, versioned risk disclosure and consent persistence
- Bilingual API client with an in-memory JWT and one automatic re-auth on an expired token
- Notification center with unread state, mark-read/mark-all and a header entry
- Per-type notification switches and quiet hours with locale-formatted time selects
- Settings for language, timezone, theme, haptics and number format
- Tenant-scoped JSON/CSV export, account deletion and an About screen

Feature screens come next; the `/design` review route remains available.

## Local authenticated review

The app authenticates with `Telegram.WebApp.initData`; a normal browser has none, so the gate shows
the designed "Open Smart in Telegram" state. For local UI review, a signed initData can be supplied
to the dev server only:

```powershell
# apps/web/.env.local (ignored)
VITE_DEV_INIT_DATA="query_id=...&user=...&auth_date=...&hash=..."
```

Generate it with the bot token from the ignored root `.env` using the same HMAC algorithm as
`apps/api/src/smart_api/auth/telegram.py`. Production builds never read this variable.

Feature screens must wait for the design-system review gate. Keep this app small and route-level
code-split as features arrive.
