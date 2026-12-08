/** Admin dashboard client. */

import { apiRequest } from "../../../lib/api";
import type { DashboardClient, DashboardHealth } from "./types";

export const dashboardClient: DashboardClient = {
  health(token) {
    return apiRequest<DashboardHealth>("/api/v1/admin/health", {
      headers: { Authorization: `Bearer ${token}` },
    });
  },
};
