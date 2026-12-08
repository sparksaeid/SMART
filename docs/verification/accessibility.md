# Accessibility and RTL Audit

**Date**: 2026-12-08
**Tooling**: axe-core 4.14.1 through Playwright 1.5x, Chromium
**Scope**: design system, home, more menu and admin dashboard in dark and light; fa/RTL.
**Result**: 0 critical or serious violations. All critical issues found were fixed in T-011-07.

## Automated checks

`apps/web/e2e/a11y.spec.ts` runs axe with `wcag2a`, `wcag2aa`, `wcag21aa` and `best-practice`
tags on:

| Screen | Theme | Viewport |
|--------|-------|----------|
| `/design` (all primitives and states) | dark, light | 1280x800 |
| `/` home | dark, light | 390x844 |
| `/more` menu | dark | 390x844 |
| `/admin` dashboard | dark, light | 1280x900 |

The same spec also verifies:

- **Touch targets**: every visible button, switch, tab and navigation link on home and `/design`
  is at least 44x44 px. Short chips and segmented controls now carry `min-w-11`.
- **Keyboard**: Tab reaches the Positions navigation link, the focus ring is a 2 px solid accent
  outline, Enter navigates to the Positions screen.
- **RTL**: switching to Persian sets `dir="rtl"`, mirrors the bottom navigation (first link on the
  right) and produces no horizontal overflow; axe is re-run after the switch.
- **Reduced motion**: with `prefers-reduced-motion: reduce`, transitions and animations collapse to
  0.01 ms.
- **Dialog focus**: `apps/web/src/design/useFocusTrap.test.tsx` proves initial focus, Tab and
  Shift+Tab wrapping, Escape close and focus restoration.

## Contrast fixes

The audit found 25 contrast failures on the design route. The root causes were muted text, white
text on vivid fills and light-theme semantic text on tinted backgrounds.

| Token | Before | After | Worst ratio |
|-------|--------|-------|-------------|
| dark `text-3` | `#6c7890` (4.37:1) | `#8a96ae` | 4.8:1 on surface 3 |
| light `text-3` | `#7c879b` (3.15:1) | `#5f6b80` | 4.67:1 on surface 3 |
| dark accent text on `accent-soft` | `#2f7bff` (3.7:1) | `#7aabff` | 4.77:1 on surface 3 |
| light accent text on `accent-soft` | `#1f6bee` (3.66:1) | `#1459c7` | 4.81:1 on surface 3 |
| dark solid accent + white | `#2f7bff` (3.89:1) | `#1a5fd0` (`accent-strong`) | 5.85:1, hover 5.41:1 |
| light solid accent + white | `#1f6bee` (4.78:1) | `#1657c2` (`accent-strong`) | 6.61:1 |
| dark solid danger + white | `#ff5a6a` (3.03:1) | `#c92f45` (`negative-strong`) | 5.28:1 |
| light solid danger + white | `#e5384a` (4.2:1) | `#bd2a3c` (`negative-strong`) | 5.9:1 |

Light-theme semantic text was darkened so it clears 4.5:1 on every surface and on its own 10%
tint: positive `#0a6d4b` (4.79:1), negative `#b32638` (4.8:1), warning `#7d5400` (5.06:1) and
info `#0a648f` (4.89:1). Dark negative became `#ff7b88` (4.62:1 on its tint); positive, warning
and info already passed.

Vivid colors remain available for charts, dots and progress bars. Solid interactive fills use the
new `accent-strong` / `negative-strong` tokens; text and icons use the readable semantic tokens.

## Dialog focus

Seven confirmation dialogs (account delete, paper controls, emergency stop, version upgrade and
rollback, compare period, admin strategy action, global stop) previously declared `aria-modal`
without trapping focus. `useFocusTrap` now:

1. focuses the dialog container (announced with its `aria-labelledby` title),
2. wraps Tab and Shift+Tab inside the dialog,
3. closes on Escape unless the action is busy,
4. restores focus to the trigger on close.

## Screen-reader checklist

The semantic preconditions are covered by axe and the component tests: dialogs expose
`role="dialog"`, `aria-modal` and a labelled title; icon-only controls have `aria-label`;
field errors use `role="alert"` and `aria-describedby`; busy states expose `aria-busy` and a
status label; icons are `aria-hidden`.

A live screen-reader session (NVDA on Windows or VoiceOver on macOS) was **not** executed in this
environment. Run this checklist during the T-011-11 staging soak:

1. Home: the app title, equity card and five navigation links are announced in a sensible order.
2. Open the account disconnect dialog: the title and warning are announced, Tab never leaves the
   dialog, Escape closes it and focus returns to the trigger.
3. Submit an invalid schema-form field: the error is announced and tied to the input.
4. Trigger a loading screen: the busy status is announced without repeating on every poll.
5. Switch to Persian: read order follows RTL and Latin numbers/identifiers are still clear.

## Residual risks

- The live assistive-technology pass above is a staging gate, not an automated claim.
- axe covers detectable WCAG failures only; visual chart interpretation still needs the numeric
  tables and summaries that the result screens provide.
- Inline text links are exempt from the 44 px control target; all buttons, tabs, switches and
  bottom-navigation links are covered.

## Evidence

```powershell
npm --prefix apps/web run test -- --run src/design/useFocusTrap.test.tsx
npm --prefix apps/web run e2e -- e2e/a11y.spec.ts
```

Latest run: 11 accessibility E2E tests passed, 137 frontend unit tests passed, 35 E2E scenarios
passed overall. Updated screenshots are produced by the E2E run for T-011-08.
