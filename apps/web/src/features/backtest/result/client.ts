/** Result API client. */

import { apiRequest } from "../../../lib/api";
import type { BacktestResultDto, ResultClient } from "./types";

export const resultClient: ResultClient = {
  result(token, runId, maxPoints = 500) {
    return apiRequest<BacktestResultDto>(
      `/api/v1/backtests/${runId}/result?max_points=${maxPoints}`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
  },
};
