/** Admin news client. */

import { apiRequest } from "../../../lib/api";
import type { AdminNewsClient, AdminNewsHealth, NewsImportResult, NewsSyncResult } from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const adminNewsClient: AdminNewsClient = {
  health(token) {
    return apiRequest<AdminNewsHealth>("/api/v1/admin/news/health", {
      headers: authHeaders(token),
    });
  },

  sync(token) {
    return apiRequest<NewsSyncResult>("/api/v1/admin/news/sync", {
      method: "POST",
      headers: authHeaders(token),
    });
  },

  importCsv(token, csv) {
    return apiRequest<NewsImportResult>("/api/v1/admin/news/import", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ csv }),
    });
  },
};
