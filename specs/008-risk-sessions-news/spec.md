# Feature Specification: Risk, Sessions and News

**Feature**: `008-risk-sessions-news`
**Phase**: P8
**Status**: Planned
**Source**: SRS 8.10, 8.11, 11, 14, 15; FR-090..FR-093, FR-100..FR-103, RG-1..RG-3
**Input**: An independent Risk Guard, user risk profiles, trading sessions with DST-correct gates,
and an economic-news filter used identically in backtest, paper and live.

## Why

Risk is the product's safety layer. It must be independent of strategies, enforced in one place,
explained to the user and proven across modes. Sessions/news make the strategy realistic without
hiding the rules.

## User stories

### US-1: Set my risk limits (P1)

A user edits a flat risk form: sizing mode/value, caps, positions, loss limits, drawdown, trade
count, spread/slippage, margin floors, symbols/directions, mandatory SL, profit lock and weekend
rules, with Safe/Standard/Aggressive presets and hard platform clamps.

**Independent test**: Every limit is accepted/modified/rejected with a reason; a hard platform cap
clamps the user value and the UI explains the effective value.

### US-2: Trade only in my sessions (P1)

A user defines windows per weekday in their timezone (or presets), sees a 24-hour timeline and can
choose "block new entries" vs. "also close positions" per window.

**Independent test**: DST transition fixtures evaluate the correct open/closed state and window;
backtest, paper and live use the same gate.

### US-3: Avoid news risk (P1)

A user enables news protection by impact and minutes before/after, chooses whether to protect open
positions, and sees upcoming events with a countdown and an "affects my instances" badge.

**Independent test**: A high-impact event blocks new entries in the window; a backtest without
historical news shows the "not applied" banner.

### US-4: Understand every risk decision (P2)

The user sees a localized decisions log (accepted/modified/rejected + reason) and can resume a
risk-paused instance; an emergency stop is always reachable.

**Independent test**: Each reason code maps to a fa/en message and a test; the emergency stop
requires a deliberate confirmation and pauses the instance.

## Requirements

### Risk

- **RG-1**: Every Risk Guard decision MUST be logged with a reason code and a localized,
  human-readable message.
- **RG-2**: A triggered limit MUST move the instance to `paused_by_risk`, notify the user, show a
  banner and require explicit resume (or a defined auto-resume time).
- **RG-3**: An always-reachable emergency stop MUST exist in the instance screen with haptic and
  confirmation; it pauses/flatten per the user's choice.
- The Risk Profile MUST support: sizing mode (risk %/fixed lots/fixed money) and value; max risk
  per trade and total open risk; max concurrent positions (global/per symbol); max lots; daily and
  weekly loss limits with action; max drawdown from peak; max trades/day; max consecutive losses
  -> pause; max spread/slippage; min free margin %; margin level floor; allowed/blocked symbols;
  allowed directions; mandatory SL; SL min/max sanity; profit lock; Friday/weekend flat; presets.
- Platform hard limits MUST override user settings; the UI shows the clamped effective value.
- Risk Guard MUST run between intent and execution in backtest, paper and live.

### Sessions

- **FR-090**: The economic calendar MUST sync periodically (default 30 min) into `NewsEvent`.
- **FR-091**: Per-instance news settings MUST include enable, impacts, minutes before/after,
  optional protect/close open positions, and currencies derived from symbols with manual override.
- **FR-092**: A News page MUST show an upcoming timeline by day, impact chips, currency filter,
  countdown to the next high-impact event and an "affects my instances" badge.
- **FR-093**: Backtest news filtering MUST apply only when historical news exists; otherwise show
  a clear "not applied (no data)" banner.
- **FR-100**: Per-instance windows MUST support one or more time ranges per weekday in the user's
  timezone with Tokyo/London/New York/overlap/24x5 presets.
- **FR-101**: A Sessions page MUST show a 24-hour visual timeline, current marker, open/closed
  state, overlaps and the user's active windows.
- **FR-102**: Sessions MUST be identical in backtest, paper and live; each window can block new
  entries only or also close at the end.
- **FR-103**: Optional "avoid Friday late / Sunday open" toggles with configurable times.
- **NFR-010**: IANA timezones and DST MUST be handled by `zoneinfo`; tests around transitions are
  mandatory.

## Acceptance scenarios

1. **Given** a risk profile with 1 % per trade and a 5 % hard cap, **When** a 7 % setting is saved,
   **Then** the effective value is 5 % and the UI explains the clamp.
2. **Given** a daily loss limit reached, **When** the next intent arrives, **Then** it is rejected,
   the instance is `paused_by_risk`, the user is notified and a banner appears.
3. **Given** a London window in Europe/London, **When** the DST transition occurs, **Then** the gate
   opens/closes at the correct UTC times in backtest, paper and live.
4. **Given** a high-impact event in 10 minutes with a 15/15 window, **When** a new entry is
   attempted, **Then** it is rejected with a "news" reason and the event is linked.
5. **Given** a backtest period without historical news, **When** the news filter is enabled,
   **Then** the run proceeds with a visible "news filter not applied" banner.
6. **Given** an emergency stop, **When** the user confirms the hold gesture, **Then** the instance
   stops new entries/flattens per choice, is audited and notifies the user.

## Success criteria

- Risk Guard is called on 100 % of order intents in all three modes (test/coverage).
- Every reason code has a fa/en message and a test.
- DST tests cover at least the London/New York 2024-2026 transitions.
- News sync health and cache behavior are observable; a stale feed is visibly marked.
- Emergency stop completes within one event batch and is always reachable in the UI.

## Out of scope

Live execution/reconciliation (P13), admin hard-limit editing UI (P10), trading strategy news
logic (strategies never see news; the gate is engine-level), paid news providers.

## Assumptions and dependencies

- P2 engine intent path and P3/P7 runners are accepted.
- A free keyless calendar feed is selected and recorded in an ADR (Q20); CSV fallback exists.
- Risk profile is per-user/per-instance and pinned with the instance snapshot.
