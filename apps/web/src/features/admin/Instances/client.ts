/** Admin instance operations client. */

import { apiRequest } from "../../../lib/api";
import type { AdminInstanceList, AdminInstancesClient, Maintenance } from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const adminInstancesClient: AdminInstancesClient = {
  list(token, mode, status) {
    const params = new URLSearchParams({ limit: "100" });
    if (mode) {
      params.set("mode", mode);
    }
    if (status) {
      params.set("status", status);
    }
    return apiRequest<AdminInstanceList>(`/api/v1/admin/instances?${params}`, {
      headers: authHeaders(token),
    });
  },

  pause(token, instanceId, reason) {
    return apiRequest(`/api/v1/admin/instances/${encodeURIComponent(instanceId)}/pause`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ reason }),
    });
  },

  stop(token, instanceId, reason) {
    return apiRequest(`/api/v1/admin/instances/${encodeURIComponent(instanceId)}/stop`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ reason }),
    });
  },

  globalStop(token, confirmation) {
    return apiRequest<{ stopped: number }>("/api/v1/admin/instances/emergency-stop", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ confirmation }),
    });
  },

  maintenance(token) {
    return apiRequest<Maintenance>("/api/v1/admin/maintenance", {
      headers: authHeaders(token),
    });
  },

  setMaintenance(token, enabled) {
    return apiRequest<Maintenance>("/api/v1/admin/maintenance", {
      method: "PUT",
      headers: authHeaders(token),
      body: JSON.stringify({ enabled }),
    });
  },
};
