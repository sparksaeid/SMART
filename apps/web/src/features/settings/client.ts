/** Real settings and account-data API client. */

import { ApiError, apiRequest } from "../../lib/api";
import type { AppSettings, AboutInfo, SettingsClient, SettingsUpdate } from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const settingsClient: SettingsClient = {
  get(token) {
    return apiRequest<AppSettings>("/api/v1/settings", {
      headers: authHeaders(token),
    });
  },

  update(token, update: SettingsUpdate) {
    return apiRequest<AppSettings>("/api/v1/settings", {
      method: "PATCH",
      headers: authHeaders(token),
      body: JSON.stringify(update),
    });
  },

  async exportData(token, format) {
    const response = await fetch("/api/v1/me/export", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(token),
      },
      body: JSON.stringify({ format }),
    });
    if (!response.ok) {
      let message = `Export failed with status ${response.status}`;
      try {
        const body = (await response.json()) as { error?: { message?: string } };
        message = body.error?.message ?? message;
      } catch {
        // Keep the status message for non-JSON errors.
      }
      throw new ApiError(response.status, "export_failed", message);
    }
    return response.blob();
  },

  deleteAccount(token) {
    return apiRequest<void>("/api/v1/me", {
      method: "DELETE",
      headers: authHeaders(token),
      body: JSON.stringify({ confirm: "DELETE" }),
    });
  },

  about(language = "en") {
    return apiRequest<AboutInfo>(`/api/v1/settings/about?language=${language}`);
  },
};
