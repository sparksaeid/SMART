# Feature Specification: Market Data

**Feature**: `004-market-data`
**Phase**: P4
**Status**: In progress
**Source**: SRS 12; D15; FR-051, FR-055
**Input**: Platform-supplied M1 history from the broker feed, stored as versioned Parquet, with
coverage/quality reporting and symbol normalization.

## Why

Backtests are only honest if the platform controls the data: the same broker feed, documented
coverage, deterministic timeframe derivation and a versioned identity included in the cache key.

## User stories

### US-1: Pick a period, get valid data (P1)

A user selects only a date range; the platform checks coverage, shows the available range when it
is insufficient, and never silently runs on a partial series.

**Independent test**: A request beyond coverage returns a clear "available: from -> to" response
and does not start a job.

### US-2: Trust the data quality (P1)

The admin sees coverage and a quality report: gaps, duplicates, outliers, zero-volume runs and
spread sanity, with bad ranges excluded and flagged.

**Independent test**: A fixture with a gap/duplicate/outlier is detected and reported with ranges.

### US-3: Use the broker's symbols (P2)

A normalized symbol (EURUSD) maps to the broker's suffix (EURUSD.a) and contract specs without
leaking the suffix into strategies or the UI.

**Independent test**: The mapping resolves both directions and rejects unknown symbols.

## Requirements

- **FR-051**: The platform MUST supply historical data and validate coverage; missing coverage
  MUST be reported with the available range and MUST NOT run silently.
- **FR-055**: Symbol contract specs (digits, tick size/value, contract size, lot step/min/max,
  swap, commission) MUST be available to the engine and labelled in results.
- **MD-1**: A `MarketDataProvider` port MUST expose `get_candles(symbol, timeframe, from, to)`,
  `get_symbol_spec(symbol)` and `stream_quotes(symbols)`.
- **MD-2**: A platform-owned data terminal (MT5) MUST sync M1 bars including the per-bar spread
  and symbol specs for supported symbols; the sync MUST request the deepest available history.
- **MD-3**: Candles MUST be stored as Parquet per broker/symbol/month; M5..D1 MUST be derived
  deterministically from M1.
- **MD-4**: `data_version` MUST be a hash of coverage + last sync and MUST be part of the backtest
  cache key.
- **MD-5**: Quality checks MUST detect gaps (excluding weekends/holidays), duplicates, outliers,
  zero-volume runs and spread anomalies; bad ranges are excluded and flagged.
- **MD-6**: The supported symbol list MUST be configurable (default EURUSD, GBPUSD, USDJPY,
  AUDUSD, USDCAD, USDCHF, NZDUSD, XAUUSD) with a normalization layer for broker suffixes.
- **MD-7**: An admin CSV import MUST fill gaps; imported ranges are marked with provenance.
- **MD-8**: Normal tests MUST use synthetic fixtures; no network or real broker calls.
- **NFR-004**: Sync/quality health MUST be observable (last sync, coverage, failures).
- **NFR-010**: All stored timestamps are UTC; coverage is reported in UTC.

## Acceptance scenarios

1. **Given** a 3-month request inside coverage, **When** the backtest is submitted, **Then** the
   coverage check passes and the data version is attached to the run.
2. **Given** a request ending after the last synced bar, **When** the user submits, **Then** the
   API returns the available range and no job is queued.
3. **Given** a month with a duplicate and an outlier, **When** the quality job runs, **Then** both
   are reported with ranges and excluded from the clean series.
4. **Given** `EURUSD` and broker suffix `.a`, **When** the mapping resolves, **Then** the adapter
   requests `EURUSD.a` while the strategy/UI see `EURUSD`.
5. **Given** an M1 fixture, **When** H1 is derived, **Then** the OHLC aggregation is deterministic
   and matches the hand-computed bars.

## Success criteria

- 100 % of backtest requests are coverage-checked before queueing.
- The quality report detects every injected defect in the fixture suite.
- Timeframe derivation is bit-identical across runs and machines.
- No test or CI job touches a broker or the internet.
- A full supported-symbol sync report is visible to the admin.

## Out of scope

Real terminal management and login (P6), backtest result UI (P5), live quote streaming for the UI
(P6), news data (P8). The store is read-only for strategies.

## Assumptions and dependencies

- The broker data terminal is available in P6; P4 builds against a recorded/fixture provider and
  the same interface.
- Aron symbol suffixes/contract specs are config data (Q19) verified in the P6 spike.
- Disk budget on the VPS is measured before enabling all symbols.
