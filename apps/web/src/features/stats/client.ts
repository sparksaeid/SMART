/** Account statistics API client. */

import { apiRequest } from "../../lib/api";
import type { AccountStatsData } from "./types";

export const statsClient = {
  get(token: string, accountId: string) {
    return apiRequest<AccountStatsData>(`/api/v1/accounts/${accountId}/stats`, {
      headers: { Authorization: `Bearer ${token}` },
    });
  },
};
