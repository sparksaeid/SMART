/** Real instances and backtest submission API client. */

import { apiRequest } from "../../lib/api";
import type {
  BacktestClient,
  BacktestSubmitPayload,
  BacktestSubmitResult,
  InstanceListResponse,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const backtestClient: BacktestClient = {
  listInstances(token) {
    return apiRequest<InstanceListResponse>("/api/v1/instances", {
      headers: authHeaders(token),
    });
  },

  submit(token, payload: BacktestSubmitPayload) {
    return apiRequest<BacktestSubmitResult>("/api/v1/backtests", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },
};
