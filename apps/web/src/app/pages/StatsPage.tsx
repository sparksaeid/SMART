/** Route wrapper for account statistics. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { StatsScreen } from "../../features/stats/StatsScreen";

export function StatsPage() {
  const { token } = useAuth();
  const { accountId } = useParams();
  if (!token || !accountId) {
    return null;
  }
  return <StatsScreen token={token} accountId={accountId} />;
}
