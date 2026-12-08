/** Real paper instance API client. */

import { apiRequest } from "../../lib/api";
import type { Language } from "../strategies/types";
import type {
  InstanceDetail,
  InstanceEventList,
  InstanceState,
  LiveEligibility,
  PaperAction,
  PaperClient,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const paperClient: PaperClient = {
  get(token, id) {
    return apiRequest<InstanceDetail>(`/api/v1/instances/${encodeURIComponent(id)}`, {
      headers: authHeaders(token),
    });
  },

  events(token, id, language: Language) {
    return apiRequest<InstanceEventList>(
      `/api/v1/instances/${encodeURIComponent(id)}/events?language=${language}&limit=50`,
      { headers: authHeaders(token) },
    );
  },

  control(token, id, action: PaperAction) {
    return apiRequest<InstanceState>(`/api/v1/instances/${encodeURIComponent(id)}/${action}`, {
      method: "POST",
      headers: authHeaders(token),
    });
  },

  eligibility(token, id) {
    return apiRequest<LiveEligibility>(
      `/api/v1/instances/${encodeURIComponent(id)}/live-eligibility`,
      { headers: authHeaders(token) },
    );
  },

  acceptChecklist(token, id, version: string) {
    return apiRequest<LiveEligibility>(
      `/api/v1/instances/${encodeURIComponent(id)}/live-checklist`,
      {
        method: "POST",
        headers: authHeaders(token),
        body: JSON.stringify({ version, accepted: true }),
      },
    );
  },

  emergencyStop(token, id, mode, holdMs) {
    return apiRequest<InstanceState>(`/api/v1/instances/${encodeURIComponent(id)}/emergency-stop`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ mode, hold_ms: holdMs, confirmed: true }),
    });
  },
};
