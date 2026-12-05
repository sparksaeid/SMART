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
- The Mini App shell (T-001-09) and feature screens come next.

Feature screens must wait for the design-system review gate. Keep this app small and route-level
code-split as features arrive.
