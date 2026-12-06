/** Backtest form, submission and client contracts. */

import type { StrategyInstance } from "../strategies/types";

export type Period = "1M" | "3M" | "6M" | "1Y" | "custom";

export type RunStatus = "queued" | "running" | "done" | "failed" | "canceled";

export interface BacktestFormValues {
  instanceId: string;
  symbol: string;
  timeframe: string;
  period: Period;
  startDate: string;
  endDate: string;
  balance: number;
  leverage: number;
  risk: number;
}

export type FormError =
  | "requiredInstance"
  | "requiredSymbol"
  | "requiredRange"
  | "invalidRange"
  | "rangeTooLong"
  | "balanceRange"
  | "leverageRange"
  | "riskRange";

export interface FieldErrors {
  instanceId?: FormError;
  range?: FormError;
  balance?: FormError;
  leverage?: FormError;
  risk?: FormError;
}

export interface BacktestSubmitPayload {
  instance_id: string;
  symbols: string[];
  timeframe: string;
  start: string;
  end: string;
  initial_balance: number;
  leverage: number;
  risk_percent: number;
  idempotency_key: string;
}

export interface BacktestSubmitResult {
  run_id: string;
  status: string;
  cached: boolean;
  cache_key: string | null;
  summary: Record<string, unknown> | null;
}

export interface InstanceListResponse {
  items: StrategyInstance[];
}

export interface BacktestClient {
  listInstances(token: string): Promise<InstanceListResponse>;
  submit(token: string, payload: BacktestSubmitPayload): Promise<BacktestSubmitResult>;
}

export interface BacktestStatus {
  id: string;
  status: RunStatus;
  progress: number;
  simulated_at: string | null;
  summary: Record<string, unknown> | null;
  error: string | null;
  data_version: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface ProgressMessage {
  type?: "heartbeat";
  status?: string;
  progress?: number;
  simulated_at?: string | null;
  equity?: string | null;
  error?: string;
}

export interface ProgressHandlers {
  onMessage: (message: ProgressMessage) => void;
  onOpen?: () => void;
  onClose?: () => void;
}

export interface CancelResult {
  run_id: string;
  status: string;
  accepted: boolean;
}

export interface RunningBacktestClient {
  status(token: string, runId: string): Promise<BacktestStatus>;
  cancel(token: string, runId: string): Promise<CancelResult>;
  subscribe(token: string, runId: string, handlers: ProgressHandlers): () => void;
}
