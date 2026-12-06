/** Compare run list, deltas and result overlays. */

import { apiRequest } from "../../../lib/api";
import type { BacktestStatus } from "../types";
import type { BacktestResultDto, CompareResponseDto } from "./types";

export interface RunListDto {
  items: BacktestStatus[];
  next_cursor: string | null;
}

export interface CompareClient {
  listRuns(token: string): Promise<RunListDto>;
  compare(token: string, runIds: string[]): Promise<CompareResponseDto>;
  result(token: string, runId: string, maxPoints?: number): Promise<BacktestResultDto>;
}

export const compareClient: CompareClient = {
  listRuns(token) {
    return apiRequest<RunListDto>("/api/v1/backtests?limit=50", {
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  compare(token, runIds) {
    return apiRequest<CompareResponseDto>("/api/v1/backtests/compare", {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ run_ids: runIds }),
    });
  },

  result(token, runId, maxPoints = 500) {
    return apiRequest<BacktestResultDto>(
      `/api/v1/backtests/${runId}/result?max_points=${maxPoints}`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
  },
};
