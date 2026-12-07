/** Route wrapper for one account. */

import { useParams } from "react-router-dom";

import { AccountDetail } from "../../features/accounts/AccountDetail";
import { accountClient } from "../../features/accounts/client";
import { useAuth } from "../../features/auth/AuthContext";

export function AccountDetailPage() {
  const { token } = useAuth();
  const { accountId } = useParams();
  if (!token || !accountId) {
    return null;
  }
  return <AccountDetail client={accountClient} token={token} accountId={accountId} />;
}
