/** Backtest form, submission and client contracts. */

import type { StrategyInstance } from "../strategies/types";

export type Period = "1M" | "3M" | "6M" | "1Y" | "custom";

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
