/** Route wrapper for the admin strategy catalog. */

import { useAuth } from "../../features/auth/AuthContext";
import { AdminStrategiesScreen } from "../../features/admin/Strategies/AdminStrategiesScreen";
import { adminStrategiesClient } from "../../features/admin/Strategies/client";

export function AdminStrategiesPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <AdminStrategiesScreen client={adminStrategiesClient} token={token} />;
}
