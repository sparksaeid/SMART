/** Route wrapper for admin market data. */

import { useAuth } from "../../features/auth/AuthContext";
import { AdminDataScreen } from "../../features/admin/Data/AdminDataScreen";
import { adminDataClient } from "../../features/admin/Data/client";

export function AdminDataPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <AdminDataScreen client={adminDataClient} token={token} />;
}
