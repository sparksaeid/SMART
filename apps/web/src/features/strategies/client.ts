/** Real strategy catalog and instance API client. */

import { apiRequest } from "../../lib/api";
import type {
  CatalogResponse,
  InstancePayload,
  Language,
  StrategyClient,
  StrategyDetail,
  StrategyInstance,
  VersionDetail,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const strategiesClient: StrategyClient = {
  list(token) {
    return apiRequest<CatalogResponse>("/api/v1/strategies", {
      headers: authHeaders(token),
    });
  },

  detail(token, key, language: Language) {
    return apiRequest<StrategyDetail>(
      `/api/v1/strategies/${encodeURIComponent(key)}?language=${language}`,
      { headers: authHeaders(token) },
    );
  },

  version(token, key, version, language: Language) {
    return apiRequest<VersionDetail>(
      `/api/v1/strategies/${encodeURIComponent(key)}/versions/${encodeURIComponent(version)}?language=${language}`,
      { headers: authHeaders(token) },
    );
  },

  createInstance(token, payload: InstancePayload) {
    return apiRequest<StrategyInstance>("/api/v1/instances", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },
};
