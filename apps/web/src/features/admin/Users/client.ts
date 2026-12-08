/** Admin user support client. */

import { apiRequest } from "../../../lib/api";
import type { AdminUserDetail, AdminUserList, AdminUsersClient, UserLimits } from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const adminUsersClient: AdminUsersClient = {
  list(token, query) {
    return apiRequest<AdminUserList>(
      `/api/v1/admin/users?q=${encodeURIComponent(query)}&limit=50`,
      { headers: authHeaders(token) },
    );
  },

  detail(token, userId) {
    return apiRequest<AdminUserDetail>(`/api/v1/admin/users/${encodeURIComponent(userId)}`, {
      headers: authHeaders(token),
    });
  },

  suspend(token, userId, reason) {
    return apiRequest(`/api/v1/admin/users/${encodeURIComponent(userId)}/suspend`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ reason }),
    });
  },

  unsuspend(token, userId) {
    return apiRequest(`/api/v1/admin/users/${encodeURIComponent(userId)}/unsuspend`, {
      method: "POST",
      headers: authHeaders(token),
    });
  },

  updateLimits(token, userId, limits: Partial<UserLimits>) {
    return apiRequest<{ limits: UserLimits }>(
      `/api/v1/admin/users/${encodeURIComponent(userId)}/limits`,
      {
        method: "PUT",
        headers: authHeaders(token),
        body: JSON.stringify(limits),
      },
    );
  },
};
