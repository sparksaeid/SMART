/** Account/position stream payloads. */

export interface CandlePoint {
  time: string;
  open: string;
  high: string;
  low: string;
  close: string;
}

export interface PositionUpdate {
  position_id: string;
  symbol: string;
  side: string;
  volume: string;
  open_price: string;
  current_price: string;
  stop_loss: string | null;
  take_profit: string | null;
  floating_pnl: string;
  opened_at: string;
}

export interface AccountUpdate {
  type: "account";
  balance: string;
  equity: string;
  margin_used: string;
  free_margin: string;
  floating_pnl: string;
  currency: string;
  leverage: number;
  trade_allowed: boolean;
  positions: PositionUpdate[];
  as_of: string;
}

export type StreamStatus = "idle" | "connecting" | "open" | "reconnecting" | "closed";
