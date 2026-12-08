/** Admin user support contracts. */

export interface AdminUserSummary {
  id: string;
  telegram_id: number;
  username: string | null;
  language: string;
  status: string;
  role: string;
  plan: string;
  created_at: string;
}

export interface UserLimits {
  max_concurrent: number;
  max_years: number;
  daily_quota: number;
  overflow: "reject" | "queue";
  is_override: boolean;
}

export interface AdminUserDetail extends AdminUserSummary {
  timezone: string;
  risk_ack_at: string | null;
  deleted_at: string | null;
  limits: UserLimits;
  instances: {
    id: string;
    name: string;
    strategy_key: string;
    version: string;
    status: string;
    mode: string;
    paper_status: string;
    symbols: string[];
    timeframe: string;
    created_at: string;
  }[];
  backtest_count: number;
  recent_backtests: {
    id: string;
    status: string;
    created_at: string;
    finished_at: string | null;
  }[];
}

export interface AdminUserList {
  items: AdminUserSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface AdminUsersClient {
  list(token: string, query: string): Promise<AdminUserList>;
  detail(token: string, userId: string): Promise<AdminUserDetail>;
  suspend(token: string, userId: string, reason: string): Promise<unknown>;
  unsuspend(token: string, userId: string): Promise<unknown>;
  updateLimits(
    token: string,
    userId: string,
    limits: Partial<UserLimits>,
  ): Promise<{ limits: UserLimits }>;
}
