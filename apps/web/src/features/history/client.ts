/** Deal history API and CSV client. */

import { ApiError, apiRequest } from "../../lib/api";
import type { HistoryClient, HistoryFilters, HistoryPage } from "./types";

function query(filters: HistoryFilters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== "") {
      params.set(key, String(value));
    }
  }
  const encoded = params.toString();
  return encoded ? `?${encoded}` : "";
}

export const historyClient: HistoryClient = {
  list(token, accountId, filters) {
    return apiRequest<HistoryPage>(`/api/v1/accounts/${accountId}/history${query(filters)}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  async exportCsv(token, accountId, filters) {
    const response = await fetch(`/api/v1/accounts/${accountId}/history/export${query(filters)}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) {
      throw new ApiError(response.status, "export_failed", "Could not export history");
    }
    return response.blob();
  },
};
