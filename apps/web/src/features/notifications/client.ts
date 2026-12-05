/** Real notification API client. */

import { apiRequest } from "../../lib/api";
import type {
  AppNotification,
  NotificationClient,
  NotificationList,
  NotificationPreferences,
  NotificationPreferencesUpdate,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const notificationClient: NotificationClient = {
  list(token) {
    return apiRequest<NotificationList>("/api/v1/notifications", {
      headers: authHeaders(token),
    });
  },

  markRead(token, notificationId) {
    return apiRequest<AppNotification>(`/api/v1/notifications/${notificationId}/read`, {
      method: "POST",
      headers: authHeaders(token),
    });
  },

  markAllRead(token) {
    return apiRequest<{ updated: number }>("/api/v1/notifications/read-all", {
      method: "POST",
      headers: authHeaders(token),
    });
  },

  getPreferences(token) {
    return apiRequest<NotificationPreferences>("/api/v1/notifications/preferences", {
      headers: authHeaders(token),
    });
  },

  updatePreferences(token, update: NotificationPreferencesUpdate) {
    return apiRequest<NotificationPreferences>("/api/v1/notifications/preferences", {
      method: "PATCH",
      headers: authHeaders(token),
      body: JSON.stringify(update),
    });
  },
};
