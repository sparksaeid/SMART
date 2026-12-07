/** Route wrapper for deal history. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { HistoryScreen } from "../../features/history/HistoryScreen";
import { historyClient } from "../../features/history/client";

export function HistoryPage() {
  const { token } = useAuth();
  const { accountId } = useParams();
  if (!token || !accountId) {
    return null;
  }
  return <HistoryScreen client={historyClient} token={token} accountId={accountId} />;
}
