/** Route wrapper for admin news operations. */

import { useAuth } from "../../features/auth/AuthContext";
import { AdminNewsScreen } from "../../features/admin/News/AdminNewsScreen";
import { adminNewsClient } from "../../features/admin/News/client";

export function AdminNewsPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <AdminNewsScreen client={adminNewsClient} token={token} />;
}
