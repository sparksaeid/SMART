/** Result screen contracts for finished backtests. */

export interface BreakdownDto {
  trades: number;
  wins: number;
  net_pnl: string;
  win_rate: string;
}

export interface BacktestSummaryDto {
  initial_balance: string;
  final_equity: string;
  net_profit: string;
  return_pct: string;
  max_drawdown: string;
  max_drawdown_pct: string;
  sharpe: string;
  sortino: string;
  profit_factor: string | null;
  expectancy: string;
  win_rate: string;
  avg_win: string;
  avg_loss: string;
  trade_count: number;
  avg_holding_minutes: string;
  exposure: string;
  monthly: Record<string, string>;
  r_distribution: Record<string, number>;
  long: BreakdownDto;
  short: BreakdownDto;
  weekdays: Record<string, BreakdownDto>;
  sessions: Record<string, BreakdownDto>;
  final_balance: string;
  symbol: string;
  timeframe: string;
  bars: number;
}

export interface EquityPointDto {
  time: string;
  equity: string;
}

export interface EquitySeriesDto {
  points: EquityPointDto[];
  total_points: number;
  stride: number;
  downsampled: boolean;
}

export interface BacktestResultDto {
  run_id: string;
  status: string;
  schema_version: number;
  summary: BacktestSummaryDto;
  data_version: string | null;
  equity: EquitySeriesDto;
  trades_total: number;
  finished_at: string | null;
}

export interface ResultClient {
  result(token: string, runId: string, maxPoints?: number): Promise<BacktestResultDto>;
  trades(token: string, runId: string, cursor?: number, limit?: number): Promise<TradesPageDto>;
  candles(token: string, runId: string, maxPoints?: number): Promise<CandlesPageDto>;
}

export interface TradeDto {
  side: string;
  entry_time: string;
  exit_time: string;
  pnl: string;
  r_multiple: string | null;
  symbol: string;
  entry_price: string | null;
  exit_price: string | null;
}

export interface TradesPageDto {
  items: TradeDto[];
  total: number;
  next_cursor: number | null;
}

export interface CandleDto {
  time: string;
  open: string;
  high: string;
  low: string;
  close: string;
}

export interface CandlesPageDto {
  run_id: string;
  symbol: string;
  timeframe: string;
  candles: CandleDto[];
  total_points: number;
  stride: number;
  downsampled: boolean;
}

export interface MetricDeltaDto {
  first: string | null;
  second: string | null;
  delta: string | null;
}

export interface CompareRunDto {
  run_id: string;
  symbol: string;
  timeframe: string;
}

export interface CompareResponseDto {
  runs: CompareRunDto[];
  deltas: Record<string, MetricDeltaDto>;
}
