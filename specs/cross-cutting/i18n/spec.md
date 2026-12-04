# Cross-Cutting Specification: Internationalization

**Feature**: `cross-cutting/i18n`
**Status**: Planned
**Source**: SRS 16.2, 16.6, 21; FR-004, FR-121, NFR-009, UX-005, UX-016
**Input**: First-class Persian (fa, RTL) and English (en, LTR) across the Mini App, bot messages,
notifications, strategy parameter text and formatted financial values.

## Why

The product is bilingual by requirement, not by translation afterthought. Missing keys, broken RTL,
mixed digits and untranslated bot messages are product defects.

## User stories

### US-1: Switch language at runtime (P1)

A user changes language in onboarding or settings; every screen, sheet, bot message and notification
follows, and the choice persists on the server.

**Independent test**: Switch fa/en on all foundation screens; no key falls back to English in fa
mode; reload keeps the choice.

### US-2: Read a correct RTL/LTR layout (P1)

Persian layouts mirror direction, keep numbers/prices LTR, use Vazirmatn and correct line-height;
English uses Inter; charts and directional icons behave correctly.

**Independent test**: A 2x2 matrix (fa/en x dark/light) at 360/430 px has no clipped text, wrong
arrow or reversed order.

### US-3: Receive localized messages (P2)

Bot notifications, risk reasons, validation errors and strategy parameter labels appear in the
user's language with correct names/units.

**Independent test**: Every notification/reason/param fixture renders in both languages; missing
keys fail CI.

## Requirements

- **NFR-009**: No hard-coded UI strings; `fa.json` and `en.json` key parity MUST be checked in CI;
  every key MUST have both languages.
- **FR-004**: Language MUST switch at runtime, persist on the server and flip RTL/LTR correctly.
- **FR-121**: Notifications MUST be localized, concise and deep-link into the Mini App; quiet hours
  and per-type preferences apply.
- **UX-005**: Logical CSS properties, mirrored directional icons, LTR numbers inside RTL, locale
  fonts and digits.
- **UX-016**: Money/percent/price formatting MUST use the user's locale, explicit currency/unit,
  consistent decimals and not rely on color alone.
- Parameter schemas MUST provide `i18n.fa` and `i18n.en` titles/descriptions for every field (P3).
- Errors and API messages MUST use stable codes; the client maps them to localized text (never
  show raw English server text to a Persian user).
- The bot MUST use the same translation source/keys as the Mini App where possible.

## Acceptance scenarios

1. **Given** a user on fa, **When** they open every P1 screen, **Then** no key is missing and the
   layout is RTL with LTR numbers.
2. **Given** a new translation key added only to `en.json`, **When** CI runs, **Then** it fails with
   the missing key path.
3. **Given** a risk rejection, **When** the notification is sent, **Then** the reason is localized
   and the deep link opens the instance.
4. **Given** a money value in fa, **When** it is displayed, **Then** digits/grouping follow the
   locale and the currency/unit is explicit.
5. **Given** a strategy schema, **When** the form renders in fa, **Then** every field has a Persian
   title/helper from `i18n.fa`.

## Success criteria

- 100 % key parity; zero hard-coded strings found by the lint/check.
- The 2x2 screenshot matrix passes review with no RTL/LTR defects.
- All notification/reason/error fixtures exist in both languages.
- Formatting tests cover fa/en, positive/negative, zero, large numbers and multiple currencies.
- Bot and Mini App translations stay consistent (shared glossary).

## Out of scope

Languages other than fa/en in 1.0.0, automatic machine translation, per-region dialects. The
architecture (namespaced keys, locale files) allows adding a language later.

## Assumptions and dependencies

- P1 frontend scaffold and design tokens exist.
- A native-quality Persian copy review is part of the P11 gate.
- `Intl`/`zoneinfo` data is available in the runtime; no CDN fonts.
