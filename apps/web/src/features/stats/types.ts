/** Account statistics payload. */

export interface DailyPnl {
  day: string;
  profit: string;
  trades: number;
}

export interface AccountStatsData {
  pnl_today: string;
  pnl_week: string;
  pnl_month: string;
  total_trades: number;
  wins: number;
  losses: number;
  breakeven: number;
  win_rate: string;
  profit_factor: string | null;
  avg_r: string | null;
  max_drawdown: string;
  best_trade: string | null;
  worst_trade: string | null;
  calendar: DailyPnl[];
}
