# Implementation Plan: Internationalization

**Feature**: `cross-cutting/i18n`
**Status**: Planned
**Constitution**: principle VI

## Structure

```
apps/web/src/locales/
  en/common.json, auth.json, home.json, positions.json, strategies.json,
     backtest.json, risk.json, sessions.json, news.json, settings.json, errors.json
  fa/... same namespaces
scripts/check_i18n_keys.py     # parity + unused keys + placeholder parity
```

- Namespaces are per screen/domain; keys are stable and semantic (`positions.empty.title`).
- No string concatenation for sentences; use interpolation/plurals via i18next.
- Server returns stable error/reason codes; the client maps `errors.<code>` and falls back to a
  generic localized message, never raw English.
- Strategy params carry `i18n.fa/en` in the schema; the UI reads the user's locale with an English
  fallback only if a key is missing (which CI prevents).
- Bot messages use the same key names in a bot-specific namespace generated from the shared JSON;
  no duplicated prose.

## RTL/LTR

- `<html dir>` and `lang` are set from the user locale; logical CSS properties only.
- `ChevronRight`/back arrows mirror; charts, clocks, plus/minus and media controls do not.
- Numbers/prices are wrapped in `dir="ltr"` with tabular numerals; Persian digits are a setting.
- Fonts: Inter (Latin) + Vazirmatn (Persian) self-hosted; Persian +1 px size/+2 line-height.

## Formatting

- `formatMoney(value, currency, locale)`, `formatPercent`, `formatPrice`, `formatDate`,
  `formatDuration` in `lib/format.ts` using `Intl`.
- Money input/output uses `Decimal` at the API boundary; formatting never changes the value.
- Timezone display uses `Intl.DateTimeFormat` with the user's IANA zone; storage is UTC.
- Tests: fa/en, positive/negative/zero, large numbers, currencies, DST dates.

## Bot

- aiogram middleware resolves the user's language; every handler uses `t(key, lang, **params)`.
- Deep links include the route and entity id; messages stay short with a single primary action.
- Notification templates are versioned; a missing template fails the test, not the send.

## Checks

- `check_i18n_keys.py`: key parity, empty values, placeholder parity (`{name}`), duplicate keys,
  unused keys (warn), and schema `i18n` completeness.
- CI runs the check; a PR with a missing translation fails.
- Optional pseudo-locale test for layout expansion (not shipped).

## Testing

- Unit: formatters, language resolver, error-code mapping, pluralization.
- Component: render each screen in fa/en; RTL snapshots; no raw key in the DOM.
- E2E: switch language, navigate all tabs, send a fixture notification, verify fa text.
- Visual: 2x2 matrix screenshots in `docs/design/`.

## Risks

- Translation drift between bot and app: shared keys/glossary and one review pass.
- RTL bugs in third-party components: wrap/override with logical styles; test on device.
- Font licensing/size: self-host subset WOFF2; verify license and load performance.
- Persian copy quality: native review in P11, not machine translation.
