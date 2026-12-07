/** Real economic calendar client. */

import { apiRequest } from "../../lib/api";
import type { NewsClient, NewsEvent, NewsHealth, NewsQuery } from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const newsClient: NewsClient = {
  list(token, query: NewsQuery) {
    const params = new URLSearchParams({
      from: query.from,
      to: query.to,
      limit: "200",
    });
    if (query.currency) {
      params.set("currency", query.currency);
    }
    if (query.impact) {
      params.set("impact", query.impact);
    }
    if (query.affectsOnly) {
      params.set("affects_only", "true");
    }
    return apiRequest<{ items: NewsEvent[] }>(`/api/v1/news?${params.toString()}`, {
      headers: authHeaders(token),
    });
  },

  health(token) {
    return apiRequest<NewsHealth>("/api/v1/news/health", { headers: authHeaders(token) });
  },
};
