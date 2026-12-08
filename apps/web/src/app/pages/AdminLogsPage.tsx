/** Route wrapper for admin log and audit search. */

import { useAuth } from "../../features/auth/AuthContext";
import { AdminLogsScreen } from "../../features/admin/LogViewer/AdminLogsScreen";
import { adminLogsClient } from "../../features/admin/LogViewer/client";

export function AdminLogsPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <AdminLogsScreen client={adminLogsClient} token={token} />;
}
