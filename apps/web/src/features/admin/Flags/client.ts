/** Admin flags and broadcast client. */

import { apiRequest } from "../../../lib/api";
import type {
  AdminFlagsClient,
  BroadcastBody,
  BroadcastPreview,
  BroadcastResult,
  PlatformFlags,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const adminFlagsClient: AdminFlagsClient = {
  flags(token) {
    return apiRequest<PlatformFlags>("/api/v1/admin/flags", {
      headers: authHeaders(token),
    });
  },

  saveFlags(token, flags: Partial<PlatformFlags>) {
    return apiRequest<PlatformFlags>("/api/v1/admin/flags", {
      method: "PUT",
      headers: authHeaders(token),
      body: JSON.stringify(flags),
    });
  },

  preview(token, payload: BroadcastBody) {
    return apiRequest<BroadcastPreview>("/api/v1/admin/broadcast/preview", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },

  broadcast(token, payload: BroadcastBody) {
    return apiRequest<BroadcastResult>("/api/v1/admin/broadcast", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },
};
