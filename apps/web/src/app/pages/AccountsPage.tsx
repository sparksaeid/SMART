/** Route wrapper for the account list. */

import { AccountsList } from "../../features/accounts/AccountsList";
import { accountClient } from "../../features/accounts/client";
import { useAuth } from "../../features/auth/AuthContext";

export function AccountsPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <AccountsList client={accountClient} token={token} />;
}
