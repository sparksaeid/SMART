/** Admin flags and broadcast contracts. */

export interface PlatformFlags {
  live_trading_enabled: boolean;
  risk_max_risk_percent: string;
  risk_max_total_open_percent: string;
  risk_max_daily_loss_percent: string;
  backtest_max_concurrent: number;
  backtest_max_years: number;
  backtest_daily_quota: number;
  updated_at: string | null;
  updated_by: string | null;
}

export interface BroadcastBody {
  target: "all" | "ids";
  user_ids?: string[];
  title_en: string;
  title_fa: string;
  body_en: string;
  body_fa: string;
}

export interface BroadcastPreview {
  targeted: number;
  sample: { user_id: string; telegram_id: number; username: string | null; language: string }[];
  title_en: string;
  title_fa: string;
  body_en: string;
  body_fa: string;
}

export interface BroadcastResult {
  targeted: number;
  queued: number;
  deferred: number;
  suppressed: number;
}

export interface AdminFlagsClient {
  flags(token: string): Promise<PlatformFlags>;
  saveFlags(token: string, flags: Partial<PlatformFlags>): Promise<PlatformFlags>;
  preview(token: string, payload: BroadcastBody): Promise<BroadcastPreview>;
  broadcast(token: string, payload: BroadcastBody): Promise<BroadcastResult>;
}
