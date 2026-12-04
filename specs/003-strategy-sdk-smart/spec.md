# Feature Specification: Strategy SDK and Smart v1.0.0

**Feature**: `003-strategy-sdk-smart`
**Phase**: P3
**Status**: Planned
**Source**: SRS 8.4, 8.5, 9; FR-030..FR-032, FR-040..FR-046, D14
**Input**: A safe strategy plugin contract, the first strategy (Smart), and the flat schema-driven
settings experience.

## Why

Strategies are code owned by the admin, but their parameters are user-facing. A typed SDK plus a
schema contract lets the UI render any strategy without new frontend code, and lets Smart prove
the whole product end to end.

## User stories

### US-1: Browse the strategy catalog (P1)

A user sees published strategies with a plain-language description, version, risk tag and
supported symbols/timeframes, and opens a detail page with changelog and sample performance.

**Independent test**: The catalog lists only published versions; a draft/deprecated version is
not selectable; the disclaimer is visible.

### US-2: Tune a strategy in one flat form (P1)

A user opens a strategy instance and edits parameters in one scrollable form with labels, helper
text, units, validation, reset-to-default, search, presets and a diff chip.

**Independent test**: Adding a new parameter to the schema shows it in the UI with zero frontend
changes; invalid values block Save; the diff chip lists exactly the changed fields.

### US-3: Run Smart v1.0.0 (P1)

A user creates an instance with Smart and gets EMA-crossover signals with ATR stops, optional
trend filter, R-multiple TP, trailing/breakeven and direction filtering.

**Independent test**: A fixed candle fixture produces the expected signals, SL/TP and golden
trade list; changing a parameter changes the result deterministically.

### US-4: Publish a strategy safely (P2)

The admin publishes a version through the CLI; tests and a golden backtest run first, a content
hash is stored, and the version becomes immutable.

**Independent test**: Publishing a changed file without a version bump fails; a published hash
mismatch is rejected at load.

## Requirements

### Strategy contract

- **FR-030**: The catalog MUST list published strategies with name, short description, current
  version, risk level and supported symbols/timeframes.
- **FR-031**: Strategy detail MUST show description, plain-language logic, version history,
  changelog and sample performance labelled "historical, not a guarantee".
- **FR-032**: Users MUST create strategy instances from a version by choosing account or paper,
  symbols, timeframe and settings.
- **FR-040**: `params_schema` MUST render as one flat, scrollable form in schema order; no tabs,
  groups, accordions or section dividers.
- **FR-041**: Widgets MUST support number+stepper, slider+chip, segmented, switch, select sheet,
  time range, multi-select chips and text, with label, helper (en+fa), unit, min/max/step,
  default and reset.
- **FR-042**: Validation MUST be live and inline; Save is disabled until valid; dirty state and
  unsaved-changes guard are required.
- **FR-043**: A sticky bar MUST show Backtest, Save and a diff chip that opens a changed-values
  sheet.
- **FR-044**: A new strategy or parameter MUST require zero frontend code; only the schema changes.
- **FR-045**: Named per-user/per-strategy presets MUST include Conservative, Balanced and
  Aggressive defaults from the strategy.
- **FR-046**: A search field MUST filter fields by label.

### SDK and Smart

- The SDK MUST expose `Strategy`, `Context`, `Intent`, a Pydantic params base, `timeframes`,
  `warmup_bars`, `symbols_hint`, `migrate_params` and serializable state.
- Strategies MUST be pure decision functions: no broker/DB/network/clock access; the engine owns
  execution, costs, risk, sessions and news.
- Smart v1.0.0 MUST implement EMA crossover on closed bars, optional EMA-200 trend filter,
  ATR-based SL, R-multiple TP, optional trailing/breakeven, direction filter, max spread, one
  position per symbol, and the documented presets.
- Each version MUST live in `packages/strategies/smart/v1_0_0/` with `strategy.py`,
  `CHANGELOG.md`, `manifest.json`, tests and a golden fixture.
- Loader MUST verify the content hash before import; published versions are immutable.
- Every parameter MUST have en+fa title/description and valid UI hints.

## Acceptance scenarios

1. **Given** a published Smart version, **When** the catalog is opened, **Then** the card/detail
   show version, changelog, supported symbols/timeframes and the performance disclaimer.
2. **Given** the Smart schema, **When** the instance setup opens, **Then** one flat form renders
   every field in order with fa/en labels, units and defaults.
3. **Given** an invalid `fast_period >= slow_period`, **When** the user edits, **Then** inline
   validation blocks Save and explains the constraint.
4. **Given** a user changes three fields, **When** they tap the diff chip, **Then** exactly those
   three values are listed with old and new values.
5. **Given** the golden candle fixture, **When** Smart v1.0.0 runs, **Then** the stored trade list
   and SL/TP values match exactly.
6. **Given** a modified strategy file, **When** the loader runs, **Then** the content-hash check
   fails and the version is not executed.

## Success criteria

- A new parameter added to a test strategy appears in the UI without a frontend change.
- Smart's golden test is deterministic across runs and worker processes.
- 100 % of schema parameters have en+fa text and a valid widget hint (CI check).
- The form remains usable at 360 px and 430 px in both directions with no clipped control.
- Published versions cannot be mutated; a hash mismatch is a hard failure.

## Out of scope

Backtest execution and result screens (P5), real accounts (P6), paper/live runners (P7/P13),
version upgrade/rollback UX (P9). The SDK leaves `migrate_params` ready for P9.

## Assumptions and dependencies

- The engine (P2) exposes the context/intent types this SDK consumes.
- The admin identity and publish path are defined in P1/P10; P3 uses a CLI first.
- Aron symbol suffixes are config-driven; Smart declares normalized symbols and the mapping layer
  resolves them (P4/P6).
