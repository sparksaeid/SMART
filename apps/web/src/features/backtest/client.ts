/** Real instances and backtest submission API client. */

import { apiRequest } from "../../lib/api";
import type {
  BacktestClient,
  BacktestStatus,
  BacktestSubmitPayload,
  BacktestSubmitResult,
  CancelResult,
  InstanceListResponse,
  ProgressHandlers,
  ProgressMessage,
  RunningBacktestClient,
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

export const runningBacktestClient: RunningBacktestClient = {
  status(token, runId) {
    return apiRequest<BacktestStatus>(`/api/v1/backtests/${runId}`, {
      headers: authHeaders(token),
    });
  },

  cancel(token, runId) {
    return apiRequest<CancelResult>(`/api/v1/backtests/${runId}/cancel`, {
      method: "POST",
      headers: authHeaders(token),
    });
  },

  subscribe(token, runId, handlers: ProgressHandlers) {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(
      `${protocol}//${window.location.host}/api/v1/ws/backtests/${runId}?token=${encodeURIComponent(token)}`,
    );
    socket.onopen = () => handlers.onOpen?.();
    socket.onmessage = (event) => {
      try {
        handlers.onMessage(JSON.parse(String(event.data)) as ProgressMessage);
      } catch {
        // Malformed frames are ignored; the next valid frame updates the screen.
      }
    };
    socket.onclose = () => handlers.onClose?.();
    return () => socket.close();
  },
};
