# Design system review

Status: design tokens and base primitives implemented in T-001-07. Feature screens remain gated
until the review is complete.

## How to review

1. Run `npm --prefix apps/web run dev`.
2. Open `/design`.
3. Check every component in **dark/light × fa/en** at **360 px and 430 px**.
4. Verify:
   - 44 px touch targets and visible focus
   - RTL/LTR mirroring and LTR financial numbers
   - tabular numerals and correct currency/unit
   - no clipping, no horizontal scroll, no raw keys
   - reduced-motion behavior
5. Capture screenshots into `docs/design/screenshots/` (manual or Playwright) when the
   screenshot tooling task runs. This repository currently records the checklist and component
   coverage; screenshots are not fabricated.

## Captured screenshots (2026-12-05)

Desktop full-page captures from the running `/design` route via the in-app browser:

- [Dark / English](screenshots/design-dark-en.png)
- [Light / English](screenshots/design-light-en.png)
- [Light / Persian](screenshots/design-light-fa.png)
- [Dark / Persian](screenshots/design-dark-fa.png)

Shell (T-001-09), viewport captures:

- [Shell dark / English](screenshots/shell-dark-en.png)
- [Shell dark / Persian](screenshots/shell-dark-fa.png)

First launch and consent (T-001-05b), viewport captures from a signed local Telegram session:

- [First launch dark / English](screenshots/first-launch-dark-en.png)
- [First launch dark / Persian](screenshots/first-launch-dark-fa.png)
- [Consent dark / English](screenshots/consent-dark-en.png)
- [Consent dark / Persian](screenshots/consent-dark-fa.png)
- [Home dark / Persian](screenshots/home-dark-fa.png)

Notifications (T-001-11), viewport captures with seeded local data:

- [Notifications dark / English](screenshots/notifications-dark-en.png)
- [Notifications dark / Persian](screenshots/notifications-dark-fa.png)
- [Notification settings dark / English](screenshots/notification-preferences-dark-en.png)
- [Notification settings dark / Persian](screenshots/notification-preferences-dark-fa.png)

Settings and account data (T-001-12):

- [Settings dark / English](screenshots/settings-dark-en.png)
- [Settings dark / Persian](screenshots/settings-dark-fa.png)
- [About dark / English](screenshots/about-dark-en.png)
- [About dark / Persian](screenshots/about-dark-fa.png)
- [Account deleted dark / English](screenshots/account-deleted-dark-en.png)

The required **360 px and 430 px mobile matrix** is still owned by T-DS-14/T-I18N-06; these
desktop captures are not a substitute and no mobile screenshot is claimed.

## Source of truth

- SRS 16.8 tokens are authoritative; `apps/web/src/design/tokens.css` mirrors them.
- `ui-ux-pro-max` was used only for UX checks (labels, touch targets, focus, contrast); its generic
  palette/font suggestions do not override the SRS.
- The `/design` route is developer-facing and intentionally minimal; the Mini App shell and feature
  screens are T-001-09 and later.

## Base primitives

Button, IconButton, Card, ListRow, Badge, Chip, Switch, Slider, NumberStepper, Select, Tabs,
Segmented, ProgressRing, Banner, LanguageSwitch, ThemeToggle.

Charts, SchemaForm, sheets, skeletons, empty/error states and motion components are scheduled in
their own tasks (T-DS-08..T-DS-14, T-001-08, T-003-11).
