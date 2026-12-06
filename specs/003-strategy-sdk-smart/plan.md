# Implementation Plan: Strategy SDK and Smart v1.0.0

**Feature**: `003-strategy-sdk-smart`
**Status**: Planned
**Constitution**: principles II, III, V, VII

## Technical context

- `packages/strategy_sdk`: Pydantic v2 base classes, `Context`, `Intent`, schema helpers.
- `packages/strategies/smart/v1_0_0`: Smart implementation, manifest, changelog, tests, golden.
- `packages/engine`: consumes the SDK; `packages/risk` is a separate gate.
- API: `/strategies`, `/strategies/{key}/versions`, `/instances`, `/presets`.
- Frontend: `SchemaForm` generic renderer, flat instance setup, catalog/detail screens.

## SDK design

```python
class Strategy(ABC):
    key: ClassVar[str]
    version: ClassVar[str]
    Params: ClassVar[type[BaseModel]]
    timeframes: ClassVar[list[str]]
    warmup_bars: ClassVar[int]
    symbols_hint: ClassVar[list[str] | None]

    def __init__(self, params: BaseModel) -> None: ...
    def on_bar(self, ctx: Context) -> list[Intent]: ...
    def on_tick(self, ctx: Context) -> list[Intent]: ...
    @staticmethod
    def migrate_params(old_version: str, old: dict[str, Any]) -> dict[str, Any]: ...
    def get_state(self) -> dict[str, Any]: ...
    def set_state(self, state: dict[str, Any]) -> None: ...
```

- `Intent` is a closed union: `Open`, `Modify`, `ModifyPosition`, `Close`, `Nothing`. `ModifyPosition`
  changes an open position's stop/target; `Modify` changes a resting order. It carries a stable
  `tag` and optional `size_hint`; it never carries credentials or broker tickets.
- `Context` is a read-only facade over engine views: `bars`, `ind`, `position`, `account`, `now`,
  `symbol_spec`. No method mutates engine state.
- Params use `json_schema_extra={"ui": ..., "step": ..., "unit": ..., "i18n": {"fa": ...}}`.
  `ui` is one of `number|slider|switch|select|segmented|chips|time_range|text`.
- A JSON Schema exporter adds `x-ui`/`x-i18n` extensions for the frontend; the API serves it.
- State must be JSON-serializable and versioned (`state_version`) for runner restarts.

## Smart v1.0.0

- Inputs: closed bars only; fast/slow EMA crossover; optional EMA-200 slope filter.
- Entry: crossover in the allowed direction; max one position per symbol.
- Risk: SL = ATR(period) x multiplier; TP = SL distance x `tp_rr`; optional ATR trailing and
  breakeven at `breakeven_trigger_rr`.
- Filters: `direction` (long/short/both), `max_spread_pips`.
- Presets: Conservative (slower, wider ATR, lower risk), Balanced (defaults), Aggressive (faster,
  tighter stops) — preset values are strategy data, not frontend logic.
- `migrate_params` is identity in v1.0.0 but the contract exists for P9.

## Packaging and publishing

- `manifest.json`: key, version, engine compatibility, content hash, created_at, changelog refs.
- Loader: read manifest, hash the version directory (excluding manifest hash field), compare,
  then import from a path; rejected on mismatch.
- Publish CLI `smartctl strategy publish <key> <version>` runs unit + golden tests, computes the
  hash, and inserts a `StrategyVersion` row (immutable). A draft can be unpublished; published
  cannot be edited.
- The strategies package is trusted, admin-authored code. User input is only parameters.

## Frontend SchemaForm

- `SchemaForm` reads the JSON Schema and renders one flat list in schema order.
- Field registry maps `ui` -> component; every field shows label, helper, unit, reset and inline
  error. `show_if` adds/removes fields with a small animation but no grouping.
- `useSchemaForm` owns values, dirty diff, validation (Zod generated from schema) and presets.
- Search filters by localized label; no virtualization until a real long form exists (YAGNI).
- Sticky bar: Backtest (secondary), Save (primary), diff chip. Unsaved guard on navigation.
- Instance setup also renders symbols, timeframe, risk, sessions and news as flat rows (P7/P8).

## Data model

- `strategies`: key, name, description, status.
- `strategy_versions`: strategy_id, semver, changelog(en/fa), params_schema JSONB, defaults,
  min_engine_version, content_hash, status, published_at.
- `strategy_instances`: user_id, account_id nullable (paper), strategy_version_id pinned, params
  JSONB, symbols, timeframe, risk_profile_id, sessions_config, news_config, state.
- `presets`: user_id, strategy_key, name, params JSONB, is_default.

## Testing

- SDK contract tests (a dummy strategy implements every member).
- Schema tests: every param has en/fa text, widget, bounds; schema export snapshot.
- Smart unit tests: crossover, filter, SL/TP, trailing, breakeven, direction, spread.
- Golden test on a fixed candle set; publish rejects a hash mismatch.
- Frontend: SchemaForm renders each widget, validation/diff/search/presets, RTL snapshots.
- API integration: catalog hides drafts; instance params validate against the pinned version.

## Risks

- Schema drift between Pydantic and JSON Schema: one exporter, snapshot-tested.
- Form complexity: keep the renderer a registry, not a monolith; split files < 150 lines.
- Strategy look-ahead: the engine canary plus Smart tests on closed bars.
- Preset semantics: presets are partial params merged over defaults, validated after merge.
