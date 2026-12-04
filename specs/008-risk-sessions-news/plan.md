# Implementation Plan: Risk, Sessions and News

**Feature**: `008-risk-sessions-news`
**Status**: Planned
**Constitution**: principles II, III, V, VII

## Packages

```
packages/risk/src/smart_risk/
  profile.py      RiskProfile schema, presets, clamping
  guard.py        evaluate(intent, context) -> RiskDecision
  limits.py       daily/weekly/drawdown/consecutive helpers
  reasons.py      code -> fa/en message keys
packages/news/src/smart_news/
  provider.py     NewsProvider protocol
  calendar_feed.py free feed adapter (cached, validated)
  gate.py         blocked windows per instance
  normalize.py    UTC/currency/impact/revision mapping
packages/engine/src/smart_engine/sessions.py  SessionWindow, SessionGate
```

`packages/risk` and `sessions.py` are pure: callers inject the clock and account snapshot. The
Risk Guard returns accept/modify/reject with a reason; it never submits orders.

## Risk Guard

- Input: proposed `Intent`, account/equity snapshot, open positions/risk, daily/weekly P&L,
  drawdown peak, trade counts, config and platform hard limits.
- Output: `RiskDecision(accepted, effective_size, sl/tp adjustments, reason_code, message_key)`.
- Order of checks: global kill-switch -> instance state -> mandatory SL -> sizing/clamps -> position/
  lot caps -> spread/slippage -> margin -> daily/weekly/drawdown -> trade count/consecutive ->
  symbol/direction -> sessions/news -> profit lock/weekend.
- Every decision is recorded in `risk_decisions` with the effective values and a redacted snapshot.
- A triggered limit sets `paused_by_risk` and emits a notification; resume is explicit unless an
  auto-resume time is configured.
- Platform hard limits are loaded from config/admin settings and clamped before user values.

## Sessions

- Config: `windows: [{weekday, start, end, timezone, on_end: block|close}]`, presets as data.
- Evaluation converts local window boundaries to UTC per date with `zoneinfo`; DST gaps/folds are
  tested. Windows crossing midnight are split at the date boundary.
- `SessionGate` returns `open`, `closing_soon`, `closed` and whether to block entries or flatten.
- Backtest, paper and live call the same gate with their respective clock.

## News

- `NewsProvider` returns normalized events; the free feed adapter caches responses (Redis + disk),
  validates schema, retries with backoff and records a health status.
- `NewsGate` computes blocked windows from impact/minutes/currencies; open-position protection is
  an explicit action (breakeven/close) emitted by the runner, not the strategy.
- Historical news is stored; if coverage is missing for a backtest period, the result carries a
  `news_filter_applied=false` flag and the UI banner.
- CSV import is the fallback when the feed changes or is unavailable.

## API and UI

- `GET/PUT /risk-profiles` (+ presets), `GET/PUT /instances/{id}/sessions`,
  `GET /sessions/presets`, `GET /news?from=&to=&currency=`, `GET /news/health`.
- Instance setup renders risk/sessions/news as flat rows in the same SchemaForm rhythm (D9).
- Risk profile form: flat, grouped only by whitespace, hard-cap explanation, presets.
- Sessions page: 24h timeline, current marker, overlaps, window editor.
- News page: day timeline, impact chips, currency filter, countdown, affects badge.
- Decisions log on the instance: localized reason, effective size, time, link to the rule.

## Testing

- Unit: every limit boundary, clamp, reason mapping, sizing mode, weekend/friday rules.
- Property: no accepted intent violates a hard cap; effective risk <= configured and <= platform.
- Sessions: DST transitions, midnight windows, weekday boundaries, presets.
- News: normalization, revisions, cache/retry/health, blocked windows, no-data banner.
- Integration: profile -> intent -> decision -> pause/notify -> resume; sessions/news in backtest,
  paper and replay.
- Frontend: forms, timeline, news filters, decisions log, emergency stop, RTL.

## Risks

- Limit interactions: define precedence and test combinations; no silent override.
- DST edge cases: use zoneinfo, exhaustive fixtures, never fixed offsets.
- Free feed fragility: cache, schema validation, health, CSV fallback; never block trading silently.
- Reason-code drift: one registry shared by API/UI/tests.
