# Phase 8 verification - Gate wiring (T-008-11)

Status: done 2026-12-08
Files: `packages/engine/src/smart_engine/{gates,simulator}.py`,
`packages/risk/src/smart_risk/gates.py`,
`apps/worker/src/smart_worker/paper/runner.py`,
`apps/worker/src/smart_worker/jobs/executor.py`,
`tests/parity/test_gates_parity.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/parity/test_gates_parity.py tests/parity/test_paper_parity.py -q` | **4 passed** |
| `uv run pytest -m "not slow"` | **458 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (338 files) |

Behavior notes:

- `smart_engine.gates` defines `EntryGate` and `GateDecision(allowed, reason, quantity)`.
  `Simulator` evaluates the gate once before creating an order, emits a rejected order with
  `gate:<reason>` when blocked, applies a modified quantity when allowed, calls the optional
  `on_gate` observer for every entry decision, and never gates exits.
- `CompositeEntryGate` combines session windows, the NewsGate and the RiskGuard. It evaluates in
  that order, transfers the risk reason/effective quantity, and uses a conservative context state
  (account/equity/free margin/single-symbol position) when no richer state is supplied.
- Backtest `StrategyExecutor` and `PaperRunner` accept the same gate and observer, so the batch
  simulator and the quote-driven runner share one barrier.
- Parity tests prove a closed session, a news window and a risk size modification produce identical
  orders, events and final accounts in backtest and paper; observed decisions match.
