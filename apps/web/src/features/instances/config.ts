/** Per-instance risk, session and news configuration API. */

import { apiRequest } from "../../lib/api";

export interface InstanceSummary {
  id: string;
  name: string;
  mode: string;
  paper_status: string;
  symbols: string[];
  timeframe: string;
}

export interface InstanceConfig {
  risk_profile: Record<string, unknown>;
  session_config: Record<string, unknown>;
  news_config: Record<string, unknown>;
  caps: Record<string, unknown>;
  clamped: { field: string; requested: string; effective: string }[];
}

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const instanceConfigClient = {
  list(token: string): Promise<{ items: InstanceSummary[] }> {
    return apiRequest<{ items: InstanceSummary[] }>("/api/v1/instances", {
      headers: authHeaders(token),
    });
  },

  get(token: string, instanceId: string): Promise<InstanceConfig> {
    return apiRequest<InstanceConfig>(
      `/api/v1/instances/${encodeURIComponent(instanceId)}/config`,
      { headers: authHeaders(token) },
    );
  },

  save(
    token: string,
    instanceId: string,
    payload: Partial<Pick<InstanceConfig, "risk_profile" | "session_config" | "news_config">>,
  ): Promise<InstanceConfig> {
    return apiRequest<InstanceConfig>(
      `/api/v1/instances/${encodeURIComponent(instanceId)}/config`,
      {
        method: "PUT",
        headers: authHeaders(token),
        body: JSON.stringify(payload),
      },
    );
  },
};

export function numeric<T extends Record<string, unknown>>(value: T): T {
  const result: Record<string, unknown> = { ...value };
  for (const [key, item] of Object.entries(result)) {
    if (typeof item === "string" && item !== "" && Number.isFinite(Number(item))) {
      result[key] = Number(item);
    }
  }
  return result as T;
}
