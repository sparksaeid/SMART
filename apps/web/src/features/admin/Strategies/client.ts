/** Admin strategy catalog client. */

import { apiRequest } from "../../../lib/api";
import type {
  AdminStrategiesClient,
  AdminStrategyList,
  ChangelogUpdate,
  DeprecatePayload,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const adminStrategiesClient: AdminStrategiesClient = {
  list(token) {
    return apiRequest<AdminStrategyList>("/api/v1/admin/strategies", {
      headers: authHeaders(token),
    });
  },

  publish(token, versionId) {
    return apiRequest<{ changed: boolean }>(
      `/api/v1/admin/strategies/${encodeURIComponent(versionId)}/publish`,
      { method: "POST", headers: authHeaders(token) },
    );
  },

  updateChangelog(token, versionId, payload: ChangelogUpdate) {
    return apiRequest(`/api/v1/admin/strategies/${encodeURIComponent(versionId)}/changelog`, {
      method: "PUT",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },

  deprecate(token, versionId, payload: DeprecatePayload) {
    return apiRequest(`/api/v1/admin/strategies/${encodeURIComponent(versionId)}/deprecate`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },

  forceStop(token, versionId) {
    return apiRequest<{ stopped: number }>(
      `/api/v1/admin/strategies/${encodeURIComponent(versionId)}/force-stop`,
      { method: "POST", headers: authHeaders(token) },
    );
  },
};
