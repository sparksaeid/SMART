/** Admin dashboard health contracts. */

export interface DashboardMetrics {
  active_users: number;
  active_instances: number;
  paper_running: number;
  running_backtests: number;
  queue_depth: number | null;
  backtest_failure_rate: number | null;
  terminals: { total: number; connected: number; error: number };
}

export interface DashboardComponent {
  name: string;
  status: "ok" | "degraded" | "down" | "unknown";
  detail: string | null;
  checked_at: string;
}

export interface DashboardHealth {
  generated_at: string;
  metrics: DashboardMetrics;
  components: DashboardComponent[];
}

export interface DashboardClient {
  health(token: string): Promise<DashboardHealth>;
}
