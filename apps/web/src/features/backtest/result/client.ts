/** Result API client. */

import { apiRequest } from "../../../lib/api";
import type { BacktestResultDto, CandlesPageDto, ResultClient, TradesPageDto } from "./types";

export const resultClient: ResultClient = {
  result(token, runId, maxPoints = 500) {
    return apiRequest<BacktestResultDto>(
      `/api/v1/backtests/${runId}/result?max_points=${maxPoints}`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
  },

  trades(token, runId, cursor = 0, limit = 50) {
    return apiRequest<TradesPageDto>(
      `/api/v1/backtests/${runId}/trades?cursor=${cursor}&limit=${limit}`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
  },

  candles(token, runId, maxPoints = 300) {
    return apiRequest<CandlesPageDto>(
      `/api/v1/backtests/${runId}/candles?max_points=${maxPoints}`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
  },
};
