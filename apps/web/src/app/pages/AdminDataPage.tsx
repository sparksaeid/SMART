/** Route wrapper for admin market data. */

import { useAuth } from "../../features/auth/AuthContext";
import { AdminDataScreen } from "../../features/admin/MarketData/AdminDataScreen";
import { adminDataClient } from "../../features/admin/MarketData/client";

export function AdminDataPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <AdminDataScreen client={adminDataClient} token={token} />;
}
