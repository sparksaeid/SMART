# Tasks: Internationalization

**Feature**: `cross-cutting/i18n`
**Status**: Planned
**Rule**: no UI string ships without both languages and a test.

### T-I18N-01 - Set up react-i18next and namespaces
- **Goal**: i18next config, fa/en namespaces, language detection/persistence and `<html dir>`.
- **Files**: `apps/web/src/lib/i18n.ts`, `apps/web/src/locales/*/common.json`.
- **Acceptance**: runtime switch updates all mounted screens; reload keeps the server setting.
- **Test**: `apps/web/src/lib/i18n.test.ts`
- **Requirements**: FR-004, NFR-009
- **Depends**: T-001-06

### T-I18N-02 - Add the key-parity checker
- **Goal**: CI script for parity, empty values, placeholder parity and schema i18n completeness.
- **Files**: `scripts/check_i18n_keys.py`, `tests/unit/test_i18n_keys.py`.
- **Acceptance**: a missing fa key fails with its path; a clean tree passes.
- **Test**: `tests/unit/test_i18n_keys.py`
- **Requirements**: NFR-009
- **Depends**: T-I18N-01

### T-I18N-03 - Implement RTL/LTR and locale fonts
- **Goal**: Logical properties, mirrored icons, LTR numbers, Inter/Vazirmatn and digit setting.
- **Files**: `apps/web/src/design/rtl.css`, `apps/web/src/lib/digits.ts`.
- **Acceptance**: the 2x2 matrix has no clipping/reversal; numbers stay LTR in fa.
- **Test**: `apps/web/src/design/rtl.test.tsx`
- **Requirements**: UX-005, FR-004
- **Depends**: T-I18N-01, T-DS-02

### T-I18N-04 - Add Intl formatting helpers
- **Goal**: Money/percent/price/date/duration formatting with locale, currency and tabular digits.
- **Files**: `apps/web/src/lib/format.ts`, `tests/unit/test_format.py` (or TS test).
- **Acceptance**: fa/en, +/-/zero, large values and multiple currencies match fixtures.
- **Test**: `apps/web/src/lib/format.test.ts`
- **Requirements**: UX-016, NFR-010
- **Depends**: T-I18N-01

### T-I18N-05 - Localize bot messages and notifications
- **Goal**: Language middleware, shared keys, deep links and quiet hours.
- **Files**: `apps/bot/src/smart_bot/i18n.py`, `apps/bot/src/smart_bot/notifications.py`.
- **Acceptance**: every notification/reason fixture renders in fa/en; a missing template fails CI.
- **Test**: `tests/integration/test_bot_i18n.py`
- **Requirements**: FR-121, NFR-009
- **Depends**: T-001-10, T-I18N-02

### T-I18N-06 - Add the localization E2E and screenshot matrix
- **Goal**: Switch fa/en, navigate all screens, verify no raw keys and store 2x2 screenshots.
- **Files**: `apps/web/e2e/i18n.spec.ts`, `docs/design/i18n/*`.
- **Acceptance**: no raw key in the DOM; no clipped text at 360/430 px; screenshots stored.
- **Test**: `apps/web/e2e/i18n.spec.ts`
- **Requirements**: FR-004, UX-005, UX-020
- **Depends**: T-I18N-03, T-I18N-04, T-DS-05
