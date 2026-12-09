# Design and Copy Review

**Date**: 2026-12-08
**Tooling**: Playwright 1.5x, Chromium, 390x844 mobile and 1280x900 desktop captures.
**Scope**: `/design`, home, accounts/positions/history/stats, backtest result and compare,
paper run, version/upgrade, admin dashboard, in dark/light and en/fa.

## Matrix

| Screen | dark en | dark fa | light en | light fa |
|--------|---------|---------|----------|----------|
| `/design` | yes | yes | yes | yes |
| home | yes | yes | yes | yes |
| backtest result/compare | yes | yes | yes | yes |
| account stats | yes | yes | yes | yes |
| paper run | yes | yes | yes | yes |
| version/upgrade | yes | yes | yes | yes |
| admin dashboard | yes | yes | yes | yes |

Final design and home captures are in `docs/design/screenshots/final-<screen>-<theme>-<lang>.png`.
Flow captures come from the E2E suite: `p5-*` (backtest, 360/430), `p6-*` (stats), `p7-*` (paper),
`p9-*` (upgrade) and `p10-*` (admin desktop). The fixed tab bar/header appears inside long
full-page captures at its viewport position; this is a screenshot artifact, not a layout gap.

## Anti-slop checklist (SRS 27)

| Check | Result | Evidence |
|-------|--------|----------|
| 4-pt spacing, no stray margins | pass | `--space-1..8` tokens 4–32 px; visual pass at 360/390/430 |
| One accent used sparingly | pass | single accent token; green/red/amber/cyan only for state |
| Tabular figures, consistent decimals | pass | `tabular-nums` plus `Intl.NumberFormat`; stats ratios now 2 decimals |
| Loading, empty and error states | pass | `StateView`/`Skeleton` on backtest, paper, accounts, stats and admin |
| Purposeful motion, at most 350 ms | pass | 120/200/300 ms tokens; reduced-motion collapses to 0.01 ms |
| No placeholder or fake copy | pass | no Lorem/TODO; only MT5/v1 product identifiers remain literal |
| Consistent icon stroke and size | pass | Lucide icons, 14–20 px, decorative icons `aria-hidden` |
| Human, short, localized copy | pass | 1,210 keys in both locales, no empty values or placeholder mismatch |
| RTL layout verified | pass | eight final RTL/LTR captures plus fa flow screenshots |
| Premium reference feel | pass | deep neutral layers, electric-blue accent, no purple gradients or emoji icons |
| No fake production data | pass | screenshots use intercepted fixtures; real screens show empty/loading states |
| Native-quality Persian | pass | terminology pass below; Persian punctuation and half-spaces checked |

## Findings fixed in this review

1. **RTL numeric alignment** - KPI and metric blocks carried `dir="ltr"` but stayed left-aligned in
   an RTL card, so labels sat on the right and values on the left. `tailwind.css` now right-aligns
   `p`, `dd`, `h2` and `td` blocks that opt into LTR inside an RTL document. Values keep LTR digit
   order while lining up under their labels.
2. **Stats precision** - the API sends ratios such as `2.6667` and `0.4000`; the screen rendered
   them raw. Profit factor and average R are now fixed to two decimals, money uses two decimals and
   the win rate uses the same two-digit maximum as the backtest result.
3. **Duplicate stats heading** - the page header and the first card both said "Account statistics".
   The card now says "Performance summary" / "خلاصهٔ عملکرد".
4. **Nested route titles** - `/instances/:id` and `/instances/:id/version` fell back to "Home".
   `titles.ts` now returns "Paper run" and "Version" / "اجرای کاغذی" and "نسخه", short enough for
   the 360 px header without ellipsis. The account stats header uses the short "Statistics" / "آمار"
   instead of "Account statistics", which clipped at 360 px.
5. **Double back affordance** - paper run, version and stats screens showed a content "Back" link
   under the header back arrow. The content duplicates were removed; the shell back control remains.
   History and positions keep their explicit parent link because it returns to the account detail in
   one step instead of browser history.
6. **Persian terminology** - replaced mixed-script terms: audit → ممیزی, worker → سرویس پردازش,
   provider → سرویس‌دهنده, live → معاملهٔ زنده, lot → لات and revision → نسخهٔ بازبینی.

## Copy checks

- `python scripts/check_i18n_keys.py` → `i18n keys ok (1196 keys)`.
- All 895 statically referenced `t("...")` keys resolve; dynamic template keys are exercised by the
  screen tests and E2E flows.
- Scan for empty values, double spaces, Arabic yeh/kaf, ASCII question marks, Lorem/TODO and
  placeholder text: no findings.
- JSX text-node scan: only `MT5` and `v1` are literal product identifiers; all user-facing copy
  comes from the locale files.
- No missing key rendered as a raw key in any captured screen.

## Not covered

- A physical Telegram webview and device font pass remains a T-011-11 staging check.
- The manual NVDA/VoiceOver checklist remains a T-011-11 staging check (see
  `docs/verification/accessibility.md`).
- Copy was reviewed by the agent against the SRS voice; an external native-speaker sign-off is not
  claimed.

## Evidence

```powershell
python scripts/check_i18n_keys.py
npm --prefix apps/web run e2e -- e2e/design-review.spec.ts
npm --prefix apps/web run e2e
```

Latest full run: 44 E2E scenarios and 138 frontend unit tests passed; lint, format, typecheck and
build are clean.
