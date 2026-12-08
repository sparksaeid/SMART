# Strategy Authoring Guide

Strategies are developer-authored Python packages. Users never upload code. A version is immutable
once published; changes ship as a new SemVer version. The reference implementation is
`packages/strategies/smart/v1_0_0/`.

## Package layout

```
packages/strategies/<key>/v<major>_<minor>_<patch>/
  manifest.json       key, name, version, engine range, entrypoint, content hash
  strategy.py         Strategy subclass (one file, pure logic)
  params.py           StrategyParams subclass with flat UI/i18n hints
  presets.py          optional named parameter presets
  CHANGELOG.md        English changelog
  CHANGELOG.fa.md     Persian changelog
  golden/             candles.parquet + trades.json for the golden test
```

`packages/strategies` is mounted read-only in production. The API loads a version from the published
catalog, never from user input.

## SDK contracts

Read `packages/strategy_sdk/src/smart_strategy_sdk/` before writing code. The stable surface is:

- `Strategy` with `on_bar(ctx) -> list[Intent]` and optional `on_start`/`on_stop` hooks.
- `Context` for bars, indicators, position state, account snapshot and deterministic time.
- `Intent` variants: `Nothing`, `Open`, `ModifyPosition`, `ClosePosition`.
- `StrategyParams` (Pydantic v2) for typed parameters and cross-field validation.

Rules:

1. The strategy is pure: no network, database, filesystem or wall-clock access. Use `ctx.now` and
   `ctx.bars` so backtest, paper and live replay identically.
2. Only act on closed bars. Never use the forming bar.
3. Return `Nothing()` when there is no decision. Never return an empty list.
4. One position per symbol. Set stop-loss and take-profit on entry; do not rely on the runner.
5. Use `Decimal` for prices and sizes. Never use binary floats for money.
6. Keep `on_bar` under ~40 lines; move indicator/state helpers to small functions.

## Parameters

`params.py` defines the flat form users see. Every field needs an `ui` type and both languages:

```python
fast_ema: int = Field(
    default=20,
    ge=2,
    le=200,
    json_schema_extra={
        "ui": "number",
        "unit": "bars",
        "step": 1,
        "i18n": {
            "en": {"title": "Fast EMA", "description": "Fast EMA period for the crossover."},
            "fa": {"title": "EMA سریع", "description": "دورهٔ EMA سریع برای تقاطع."},
        },
    },
)
```

Supported `ui` types: `number`, `switch`, `select`, `chips`, `time`, `date`. Add `minimum`,
`maximum`, `step`, `unit` and `options` where relevant. Add a `model_validator` for relationships
such as `fast_ema < slow_ema`; the API surfaces the error inline.

Parameter changes are part of the version. Changing a default or range requires a new version and a
changelog entry.

## Tests

Every version needs:

- unit tests for indicators and entry/exit decisions;
- a golden backtest on `golden/candles.parquet` with the expected `golden/trades.json`;
- parameter-validation tests (bounds and cross-field errors);
- parity coverage if the logic is shared with an existing version.

Run the focused suites:

```powershell
uv run pytest packages/strategies -q
uv run pytest tests/golden tests/parity -q
```

## Publish

1. Bump the version directory and `manifest.json`; keep the engine range accurate.
2. Update `CHANGELOG.md` and `CHANGELOG.fa.md` in both languages.
3. Run `uv run pytest`, `uv run ruff check .`, `uv run mypy .`.
4. Publish through the audited CLI:

```powershell
uv run smartctl strategy publish smart 1.0.0
```

The CLI verifies the manifest, runs the version checks, computes the content hash and writes the
catalog row. Published rows are immutable. Admin can deprecate, force-stop or edit only the
changelog; a code change always requires a new version.

## Versioning rules

- **Patch**: bug fix with identical behaviour for valid parameters.
- **Minor**: new optional parameter, indicator or preset with backward-compatible defaults.
- **Major**: changed semantics, removed/renamed parameters, new engine contract or breaking
  parameter ranges. Instances do not auto-upgrade across majors.

An instance pins one version and its parameter snapshot. Upgrade/rollback is atomic, audited and
keeps the previous version in history.

## Common mistakes

- Reading the forming bar or the wall clock: results diverge between backtest, paper and live.
- Relying on the runner to add stops: the engine treats the strategy's stops as authoritative.
- Adding a parameter without fa/en copy: the API rejects incomplete schema metadata.
- Editing a published version in place: the catalog hash and golden test will fail.
- Using `float` for prices or P&L: use `Decimal` and the engine's money helpers.
