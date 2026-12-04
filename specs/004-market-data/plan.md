# Implementation Plan: Market Data

**Feature**: `004-market-data`
**Status**: Planned
**Constitution**: principles II, III, VII

## Technical context

`packages/marketdata` is a pure-ish adapter package: it may read/write files and call a provider,
but the engine only sees candle/spec values. Pandas/PyArrow handle Parquet; NumPy handles
aggregation. The data-sync worker lives in `apps/worker`.

## Interfaces

```python
class MarketDataProvider(Protocol):
    async def get_candles(self, symbol: str, timeframe: str, start: datetime, end: datetime) -> list[Candle]: ...
    async def get_symbol_spec(self, symbol: str) -> SymbolSpec: ...
    def stream_quotes(self, symbols: list[str]) -> AsyncIterator[Quote]: ...

class CandleStore(Protocol):
    def read(self, symbol: str, timeframe: str, start: datetime, end: datetime) -> Iterator[Candle]: ...
    def coverage(self, symbol: str, timeframe: str) -> Coverage: ...
    def write(self, symbol: str, timeframe: str, candles: Sequence[Candle]) -> None: ...
```

## Storage layout

```
data/candles/<broker>/<symbol>/<YYYY>/<MM>.parquet
data/specs/<broker>/<symbol>.json
data/manifests/<broker>/<symbol>.json   # coverage, last sync, data_version, quality flags
```

- Columns: `time_utc` (ms), `open/high/low/close` (Decimal-as-string or scaled int), `volume`,
  `spread` (points). Financial values are converted to `Decimal` on read.
- Partition by month; H1/D1 are derived on read and cached only if measured useful (YAGNI first).
- `data_version` = SHA-256 of the sorted manifest (coverage ranges + last sync + row counts).
- Symbol mapping: `brokers.yaml` -> broker id, server names, suffix rules, contract overrides.
- Normalization: canonical `EURUSD` <-> broker `EURUSD.a`; unknown symbols are rejected.

## Sync worker

- arq cron job per broker/symbol, incremental from the last closed M1 bar; deepest history on
  first run.
- Retries with backoff; a per-symbol lock prevents concurrent syncs; a timeout is a typed error.
- After write: quality checks, manifest update, `data_version` recompute, admin report row.
- No broker credentials in logs; the terminal adapter decrypts only at connect time (P6).

## Quality checks

- Missing minutes excluding weekends and known holidays config.
- Duplicate timestamps; out-of-order rows.
- Outliers vs. a robust median/MAD threshold; zero-volume runs.
- Spread <= 0 or > a configured cap; OHLC consistency (low <= open/close <= high).
- Bad ranges are excluded from the clean view and flagged with a reason code.

## API and admin surface

- Internal `GET /internal/data/coverage?symbol=&timeframe=` for backtest validation.
- Admin: coverage map, quality report, trigger sync, CSV import (P10 UI; P4 API).
- Public backtest API returns `available_from/available_to` when coverage is insufficient.

## Testing

- Unit: timeframe aggregation, Decimal conversion, symbol mapping, coverage math, quality rules.
- Integration: write/read Parquet round-trip; manifest/data_version stability; CSV import.
- Fixtures: tiny synthetic months with injected gaps/duplicates/outliers; no network.
- Performance: read one year of M1 for one symbol within the P2 backtest budget.

## Risks

- Parquet schema drift: version the schema and test forward compatibility.
- Decimal in Parquet: store as strings/scaled ints and convert once; never rely on float columns.
- Broker history limits: record actual coverage and refuse beyond it; never fabricate bars.
- Disk growth: measure per symbol/month; retention/archival is an ops decision in P11.
