/** Real update/upgrade/rollback client. */

import { apiRequest } from "../../lib/api";
import type {
  CompareVersionsPeriod,
  CompareVersionsResult,
  UpdateCard,
  VersionHistoryItem,
  VersioningClient,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const versioningClient: VersioningClient = {
  update(token, instanceId) {
    return apiRequest<UpdateCard>(`/api/v1/instances/${encodeURIComponent(instanceId)}/update`, {
      headers: authHeaders(token),
    });
  },

  history(token, instanceId) {
    return apiRequest<{ items: VersionHistoryItem[] }>(
      `/api/v1/instances/${encodeURIComponent(instanceId)}/version-history`,
      { headers: authHeaders(token) },
    );
  },

  upgrade(token, instanceId, versionId) {
    return apiRequest(`/api/v1/instances/${encodeURIComponent(instanceId)}/upgrade`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ version_id: versionId }),
    });
  },

  rollback(token, instanceId) {
    return apiRequest(`/api/v1/instances/${encodeURIComponent(instanceId)}/rollback`, {
      method: "POST",
      headers: authHeaders(token),
    });
  },

  compareVersions(token, instanceId, period?: CompareVersionsPeriod) {
    return apiRequest<CompareVersionsResult>(
      `/api/v1/instances/${encodeURIComponent(instanceId)}/compare-versions`,
      {
        method: "POST",
        headers: authHeaders(token),
        body: JSON.stringify(period ? { start: period.start, end: period.end } : {}),
      },
    );
  },
};
