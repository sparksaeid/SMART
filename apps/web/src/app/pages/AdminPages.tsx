/** Route wrappers for the admin panel. */

import { useAuth } from "../../features/auth/AuthContext";
import { DashboardScreen } from "../../features/admin/Dashboard/DashboardScreen";
import { dashboardClient } from "../../features/admin/Dashboard/client";
import { FlagsScreen } from "../../features/admin/Flags/FlagsScreen";
import { adminFlagsClient } from "../../features/admin/Flags/client";
import { InstancesScreen } from "../../features/admin/Instances/InstancesScreen";
import { adminInstancesClient } from "../../features/admin/Instances/client";
import { UsersScreen } from "../../features/admin/Users/UsersScreen";
import { adminUsersClient } from "../../features/admin/Users/client";

export function AdminDashboardPage() {
  const { token } = useAuth();
  return token ? <DashboardScreen client={dashboardClient} token={token} /> : null;
}

export function AdminUsersPage() {
  const { token } = useAuth();
  return token ? <UsersScreen client={adminUsersClient} token={token} /> : null;
}

export function AdminInstancesPage() {
  const { token } = useAuth();
  return token ? <InstancesScreen client={adminInstancesClient} token={token} /> : null;
}

export function AdminFlagsPage() {
  const { token } = useAuth();
  return token ? <FlagsScreen client={adminFlagsClient} token={token} /> : null;
}
