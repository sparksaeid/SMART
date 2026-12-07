/** Route wrapper for the account wizard. */

import { AddAccount } from "../../features/accounts/AddAccount";
import { accountClient } from "../../features/accounts/client";
import { useAuth } from "../../features/auth/AuthContext";

export function AddAccountPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <AddAccount client={accountClient} token={token} />;
}
