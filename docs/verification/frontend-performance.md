# Frontend Performance - Bundle and FCR

**Date**: 2026-12-08
**Build**: `npm --prefix apps/web run build`
**FCR probe**: `apps/web/scripts/frontend_fcr.mjs` (Playwright + CDP throttling)

## Bundle

| Asset | Size | Gzip |
|-------|------|------|
| Initial `index-*.js` | 522.55 KB | **169.08 KB** |
| Initial CSS | 25.58 KB | 6.71 KB |

- Initial JS is **169 KB gzip**, under the 250 KB budget. Route-level `React.lazy` split the
  accounts, backtest, strategies, paper, settings, notifications, design and admin pages into
  separate chunks (the largest lazy chunk is 26 KB minified).
- The build still prints Vite's >500 KB minified warning for the vendor core; the gzip budget is
  the release metric and is met.
- `index.html` now loads `telegram-web-app.js` with `defer`. It previously blocked the module
  script (and React paint) on a cold, throttled connection.

## First Contentful Paint

Profile: 390x844, 9 Mbps down / 1.5 Mbps up / 150 ms RTT, five cold runs against `vite preview`.

| Runs (ms) | Median | Budget |
|-----------|--------|--------|
| 624, 628, 648, 684, 744 | **648 ms** | < 1500 ms |

Raw report: `docs/verification/frontend-fcr.json`.

## Notes

- The FCR budget is met with a comfortable margin on the throttled profile.
- Fonts are self-hosted variable subsets with `font-display` swap; no render-blocking external font
  request remains.
- The same measurement can be repeated after any route or vendor change with
  `node scripts/frontend_fcr.mjs` while `vite preview` is running.
