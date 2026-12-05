# Engine performance budget

## One-year M15 fixture (2026-12-05)

| Item | Value |
|------|-------|
| Fixture | 35,040 M15 EURUSD bars (365 days) |
| Strategy | deterministic `Swing` open/close every 8 bars |
| Orders / events | 8,760 orders / 61,320 events |
| Final equity | 996.00 |
| Command | `uv run pytest tests/performance/test_backtest_speed.py -q -s` |
| Elapsed | **6.098 s** |
| Budget | **< 10 s** on a 2 vCPU worker |
| Hardware | Intel Core i3-540, 2 cores / 4 threads, 3.07 GHz |
| OS / Python | Windows 10 (10.0.19045), CPython 3.12.14 |

The test is marked `slow` and asserts the 10 s budget. The local measurement leaves roughly 3.9 s
of headroom on the 2-core target; re-measure after any hot-loop or cost-model change.
