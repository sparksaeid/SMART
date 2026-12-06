# Tasks: Strategy SDK and Smart v1.0.0

**Feature**: `003-strategy-sdk-smart`
**Status**: In progress
**Rule**: one task at a time; tests first for schema, strategy logic and publishing.

### T-003-01 - Define the strategy SDK contract
- **Status**: done 2026-12-05
- **Goal**: `Strategy`, `Context`, `Intent` union, params base, state and migrate hooks.
- **Files**: `packages/strategy_sdk/src/smart_strategy_sdk/{strategy,context,intents,params}.py`.
- **Acceptance**: a dummy strategy implements the contract; mypy strict passes; no I/O imports.
- **Test**: `tests/unit/sdk/test_contract.py`
- **Requirements**: FR-032, EN-1
- **Depends**: T-002-04

### T-003-02 - Add schema UI hints and the JSON Schema exporter
- **Status**: done 2026-12-06
- **Goal**: Pydantic params -> JSON Schema with `ui`, unit, bounds and fa/en text.
- **Files**: `packages/strategy_sdk/src/smart_strategy_sdk/schema.py`.
- **Acceptance**: every field has a valid widget and both languages; invalid hints fail CI.
- **Test**: `tests/unit/sdk/test_schema.py`
- **Requirements**: FR-041, FR-044, NFR-009
- **Depends**: T-003-01

### T-003-03 - Implement Smart parameters and presets
- **Status**: done 2026-12-06
- **Goal**: Flat Smart params with defaults, bounds, i18n and the three presets.
- **Files**: `packages/strategies/smart/v1_0_0/{params.py,presets.py}`.
- **Acceptance**: defaults validate; presets merge and re-validate; labels exist in fa/en.
- **Test**: `tests/unit/strategies/test_smart_params.py`
- **Requirements**: FR-041, FR-045
- **Depends**: T-003-02

### T-003-04 - Implement Smart indicators and signals
- **Status**: done 2026-12-06
- **Goal**: EMA crossover, trend filter, direction filter and one-position-per-symbol rule.
- **Files**: `packages/strategies/smart/v1_0_0/strategy.py`.
- **Acceptance**: hand-built crossovers produce the expected long/short intents; filters apply.
- **Test**: `tests/unit/strategies/test_smart_signals.py`
- **Requirements**: FR-032, EN-1
- **Depends**: T-003-03

### T-003-05 - Implement Smart stops, targets and management
- **Status**: done 2026-12-06
- **Goal**: ATR SL, R-multiple TP, trailing stop, breakeven and max-spread filter.
- **Files**: `packages/strategies/smart/v1_0_0/strategy.py`, `tests/unit/strategies/test_smart_risk.py`.
- **Acceptance**: SL/TP distances match the formula; trailing/breakeven only move in the safe
  direction; a wide spread blocks a new entry.
- **Test**: `tests/unit/strategies/test_smart_risk.py`
- **Requirements**: FR-032, EN-2
- **Depends**: T-003-04

### T-003-05b - Align the simulator with SDK intents and apply stop management
- **Status**: done 2026-12-06
- **Goal**: Consume `list[Intent]`, add a position-level protection intent and apply it in the
  engine before the golden fixture.
- **Files**: `packages/engine/src/smart_engine/{simulator.py,intents.py,portfolio.py}`,
  `packages/strategy_sdk/src/smart_strategy_sdk/intents.py`,
  `packages/strategies/smart/v1_0_0/strategy.py`, `tests/unit/engine/test_simulator_intents.py`,
  `tests/performance/test_backtest_speed.py`.
- **Acceptance**: every intent in a returned list is executed in order; a protection change
  tightens the stored stop and changes the next-bar exit; order-level `Modify` still works; the
  performance `Swing` fixture conforms to the list contract.
- **Test**: `tests/unit/engine/test_simulator_intents.py`
- **Requirements**: FR-032, EN-2
- **Depends**: T-003-05

### T-003-06 - Add the manifest, changelog and content hash
- **Status**: done 2026-12-06
- **Goal**: Versioned directory metadata and a canonical content hash.
- **Files**: `packages/strategies/smart/v1_0_0/{manifest.json,CHANGELOG.md}`, `packages/strategy_sdk/src/smart_strategy_sdk/loader.py`.
- **Acceptance**: a modified file fails the hash check; a matching version imports.
- **Test**: `tests/unit/sdk/test_loader.py`
- **Requirements**: FR-030, FR-031
- **Depends**: T-003-02

### T-003-07 - Store and migrate strategy versions
- **Status**: done 2026-12-06
- **Goal**: Strategy/version tables, immutable published rows and migration.
- **Files**: `migrations/versions/*_strategy_versions.py`, `apps/api/src/smart_api/models/strategy.py`.
- **Acceptance**: published rows reject updates; draft -> published transition is audited.
- **Test**: `tests/integration/test_strategy_versions.py`
- **Requirements**: FR-030, FR-031
- **Depends**: T-003-06

### T-003-08 - Add the golden Smart fixture
- **Status**: done 2026-12-06
- **Goal**: Fixed candles + expected trades so a change cannot silently alter behavior.
- **Files**: `packages/strategies/smart/v1_0_0/golden/{candles.parquet,trades.json}`, `tests/golden/test_smart_golden.py`.
- **Acceptance**: the golden run matches exactly; updating it requires a version bump decision.
- **Test**: `tests/golden/test_smart_golden.py`
- **Requirements**: FR-032, FR-058
- **Depends**: T-003-05

### T-003-09 - Add the publish CLI
- **Status**: done 2026-12-06
- **Goal**: `smartctl strategy publish` runs tests + golden, computes the hash and inserts a row.
- **Files**: `apps/api/src/smart_api/cli/strategy.py`, `tests/integration/test_publish_cli.py`.
- **Acceptance**: dirty/mismatched versions fail; a successful publish is immutable and audited.
- **Test**: `tests/integration/test_publish_cli.py`
- **Requirements**: FR-030, SEC-010
- **Depends**: T-003-07, T-003-08

### T-003-10 - Serve the catalog and schema API
- **Status**: done 2026-12-06
- **Goal**: Published catalog/detail/version endpoints and the params JSON Schema.
- **Files**: `apps/api/src/smart_api/routers/strategies.py`, `apps/api/src/smart_api/schemas/strategy.py`.
- **Acceptance**: drafts are hidden; detail includes changelog and disclaimer; schema is stable.
- **Test**: `tests/integration/test_strategy_api.py`
- **Requirements**: FR-030, FR-031, FR-044
- **Depends**: T-003-07

### T-003-11 - Build the generic SchemaForm
- **Status**: done 2026-12-06
- **Goal**: Flat schema-driven form with every widget, validation, search, presets and diff.
- **Files**: `apps/web/src/design/schema-form/*`, `apps/web/src/features/strategies/setup/*`.
- **Acceptance**: a fixture schema renders all widgets; invalid input blocks Save; RTL passes.
- **Test**: `apps/web/src/design/schema-form/*.test.tsx`
- **Requirements**: FR-040, FR-041, FR-042, FR-043, FR-044, FR-046
- **Depends**: T-003-02, T-001-07

### T-003-12 - Build catalog, detail and instance creation UI
- **Status**: done 2026-12-06
- **Goal**: Catalog cards, detail/version history and the instance setup shell.
- **Files**: `apps/web/src/features/strategies/{Catalog,Detail,InstanceSetup}.tsx`.
- **Acceptance**: only published versions selectable; the disclaimer is visible; Save creates a
  draft instance pinned to the version.
- **Test**: `apps/web/src/features/strategies/*.test.tsx`, `tests/integration/test_instances_api.py`
- **Requirements**: FR-030, FR-031, FR-032, FR-045
- **Depends**: T-003-10, T-003-11
