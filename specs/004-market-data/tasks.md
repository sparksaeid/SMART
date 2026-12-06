# Tasks: Market Data

**Feature**: `004-market-data`
**Status**: In progress
**Rule**: synthetic fixtures only; no network or broker in tests.

### T-004-01 - Define candle, quote and symbol-spec models
- **Status**: done 2026-12-06
- **Goal**: Shared immutable data types with UTC timestamps and Decimal money fields.
- **Files**: `packages/marketdata/src/smart_marketdata/types.py`, `packages/core/src/smart_core/money.py`.
- **Acceptance**: invalid OHLC/spread/time values are rejected; round-trip preserves values.
- **Test**: `tests/unit/marketdata/test_market_types.py`
- **Requirements**: FR-055, NFR-010
- **Depends**: T-002-01

### T-004-02 - Implement the provider port and fixture adapter
- **Status**: done 2026-12-06
- **Goal**: `MarketDataProvider` protocol and a deterministic fixture provider for tests/dev.
- **Files**: `packages/marketdata/src/smart_marketdata/provider.py`, `.../fixture.py`.
- **Acceptance**: fixture provider returns exact candles/specs; no network imports.
- **Test**: `tests/unit/marketdata/test_fixture_provider.py`
- **Requirements**: FR-051
- **Depends**: T-004-01

### T-004-03 - Build the Parquet candle store
- **Status**: done 2026-12-06
- **Goal**: Monthly partitioned read/write with a versioned schema and Decimal-safe encoding.
- **Files**: `packages/marketdata/src/smart_marketdata/store.py`.
- **Acceptance**: write/read round-trip is exact; schema version is recorded.
- **Test**: `tests/integration/test_candle_store.py`
- **Requirements**: FR-051, FR-055
- **Depends**: T-004-01

### T-004-04 - Derive higher timeframes deterministically
- **Status**: done 2026-12-06
- **Goal**: M5/M15/M30/H1/H4/D1 aggregation from M1 with correct boundaries.
- **Files**: `packages/marketdata/src/smart_marketdata/timeframes.py`.
- **Acceptance**: hand-computed H1/D1 fixtures match; partial buckets follow the documented rule.
- **Test**: `tests/unit/marketdata/test_timeframes.py`
- **Requirements**: FR-051
- **Depends**: T-004-01

### T-004-05 - Add symbol normalization and broker registry
- **Status**: done 2026-12-06
- **Goal**: Canonical <-> broker symbol mapping and contract overrides from `brokers.yaml`.
- **Files**: `packages/marketdata/src/smart_marketdata/symbols.py`, `brokers.yaml`.
- **Acceptance**: EURUSD <-> EURUSD.a resolves; unknown/ambiguous symbols fail with a clear error.
- **Test**: `tests/unit/marketdata/test_symbols.py`
- **Requirements**: FR-051, FR-055
- **Depends**: T-004-01

### T-004-06 - Implement coverage and data_version
- **Status**: done 2026-12-06
- **Goal**: Coverage ranges, manifest hashing and the canonical `data_version`.
- **Files**: `packages/marketdata/src/smart_marketdata/coverage.py`.
- **Acceptance**: same manifest -> same version; adding a month changes it deterministically.
- **Test**: `tests/unit/marketdata/test_coverage.py`
- **Requirements**: FR-051, FR-053
- **Depends**: T-004-03

### T-004-07 - Add quality checks and the report
- **Status**: done 2026-12-06
- **Goal**: Gap/duplicate/outlier/zero-volume/spread checks with reason codes and ranges.
- **Files**: `packages/marketdata/src/smart_marketdata/quality.py`.
- **Acceptance**: every injected defect is detected with the expected range and reason.
- **Test**: `tests/unit/marketdata/test_quality.py`
- **Requirements**: FR-051, NFR-004
- **Depends**: T-004-03, T-004-04

### T-004-08 - Build the data-sync worker
- **Status**: done 2026-12-06
- **Goal**: Incremental sync job with locks, retries, manifest update and health record.
- **Files**: `apps/worker/src/smart_worker/jobs/data_sync.py`.
- **Acceptance**: a fixture provider syncs twice without duplicates; a lock prevents overlap.
- **Test**: `tests/integration/test_data_sync.py`
- **Requirements**: FR-051, NFR-004
- **Depends**: T-004-03, T-004-06, T-004-07

### T-004-09 - Expose coverage to the backtest validator
- **Status**: done 2026-12-06
- **Goal**: Internal coverage endpoint/service used before queueing a backtest.
- **Files**: `packages/marketdata/src/smart_marketdata/service.py`, `apps/api/src/smart_api/services/data_coverage.py`.
- **Acceptance**: insufficient coverage returns available range; sufficient coverage returns the
  data version.
- **Test**: `tests/integration/test_coverage_api.py`
- **Requirements**: FR-051, FR-053
- **Depends**: T-004-06

### T-004-10 - Add CSV import and the sync health surface
- **Status**: done 2026-12-06
- **Goal**: Admin CSV gap fill with provenance and a sync/quality health summary.
- **Files**: `packages/marketdata/src/smart_marketdata/csv_import.py`, `apps/api/src/smart_api/routers/admin_data.py`.
- **Acceptance**: imported rows are marked; health shows last sync, coverage and failures.
- **Test**: `tests/integration/test_csv_import.py`
- **Requirements**: FR-051, NFR-004
- **Depends**: T-004-07, T-004-08
