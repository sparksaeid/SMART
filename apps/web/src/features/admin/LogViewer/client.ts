/** Admin log and audit client. */

import { apiRequest } from "../../../lib/api";
import type { AdminLogsClient, AuditFilters, AuditPage, LogFilters, LogPage } from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

function params(values: object): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(values as Record<string, unknown>)) {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  }
  return search.toString();
}

export const adminLogsClient: AdminLogsClient = {
  logs(token, filters: LogFilters) {
    return apiRequest<LogPage>(`/api/v1/admin/logs?${params(filters)}`, {
      headers: authHeaders(token),
    });
  },

  audit(token, filters: AuditFilters) {
    return apiRequest<AuditPage>(`/api/v1/admin/audit?${params(filters)}`, {
      headers: authHeaders(token),
    });
  },
};
