/** Shared result fixtures for the overview and details tests. */

import { vi } from "vitest";

import type { BacktestResultDto, CandleDto, ResultClient, TradeDto } from "./types";

export const RESULT: BacktestResultDto = {
  run_id: "run-123",
  status: "done",
  schema_version: 1,
  summary: {
    initial_balance: "10000",
    final_equity: "10133.77",
    net_profit: "133.77",
    return_pct: "1.3377",
    max_drawdown: "50",
    max_drawdown_pct: "0.5",
    sharpe: "1.2",
    sortino: "1.8",
    profit_factor: "1.6",
    expectancy: "8.918",
    win_rate: "53.3333",
    avg_win: "20",
    avg_loss: "-12",
    trade_count: 15,
    avg_holding_minutes: "90",
    exposure: "0.42",
    monthly: { "2025-02": "93.77", "2025-01": "40" },
    r_distribution: { "1..2": 4, "2..3": 3 },
    long: { trades: 8, wins: 5, net_pnl: "90", win_rate: "62.5" },
    short: { trades: 7, wins: 3, net_pnl: "43.77", win_rate: "42.86" },
    weekdays: {
      Monday: { trades: 5, wins: 3, net_pnl: "80", win_rate: "60" },
    },
    sessions: {
      london: { trades: 6, wins: 4, net_pnl: "95.5", win_rate: "66.67" },
    },
    final_balance: "10100",
    symbol: "EURUSD",
    timeframe: "M15",
    bars: 600,
  },
  data_version: "sha256:" + "c".repeat(64),
  equity: {
    points: [
      { time: "2025-01-01T00:00:00Z", equity: "10000" },
      { time: "2025-01-10T00:00:00Z", equity: "10050" },
      { time: "2025-02-01T00:00:00Z", equity: "10133.77" },
    ],
    total_points: 1200,
    stride: 4,
    downsampled: true,
  },
  trades_total: 15,
  finished_at: "2026-12-06T12:00:00Z",
};

export const TRADES: TradeDto[] = [
  {
    side: "buy",
    entry_time: "2025-01-02T10:00:00Z",
    exit_time: "2025-01-02T11:00:00Z",
    pnl: "10.5",
    r_multiple: "1.5",
    symbol: "EURUSD",
    entry_price: "1.1000",
    exit_price: "1.1007",
  },
  {
    side: "sell",
    entry_time: "2025-01-03T10:00:00Z",
    exit_time: "2025-01-03T12:00:00Z",
    pnl: "-2",
    r_multiple: null,
    symbol: "GBPUSD",
    entry_price: "1.1010",
    exit_price: "1.1012",
  },
  {
    side: "buy",
    entry_time: "2025-01-04T10:00:00Z",
    exit_time: "2025-01-04T11:30:00Z",
    pnl: "4.25",
    r_multiple: "0.5",
    symbol: "EURUSD",
    entry_price: "1.1015",
    exit_price: "1.1019",
  },
];

export const CANDLES: CandleDto[] = Array.from({ length: 300 }, (_, index) => {
  const base = 1.1 + index / 20000;
  return {
    time: new Date(Date.UTC(2025, 0, 2, 0, index * 15)).toISOString(),
    open: base.toFixed(5),
    high: (base + 0.0004).toFixed(5),
    low: (base - 0.0004).toFixed(5),
    close: (base + 0.0002).toFixed(5),
  };
});

export function makeClient(result = RESULT): ResultClient {
  return {
    result: vi.fn(async () => result),
    trades: vi.fn(async () => ({ items: [], total: 0, next_cursor: null })),
    candles: vi.fn(async () => ({
      run_id: "run-123",
      symbol: "EURUSD",
      timeframe: "M15",
      candles: CANDLES,
      total_points: 600,
      stride: 20,
      downsampled: true,
    })),
  };
}
