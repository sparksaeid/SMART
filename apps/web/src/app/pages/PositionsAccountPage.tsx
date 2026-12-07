/** Route wrapper for live positions. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { PositionsScreen } from "../../features/positions/PositionsScreen";

export function PositionsAccountPage() {
  const { token } = useAuth();
  const { accountId } = useParams();
  if (!token || !accountId) {
    return null;
  }
  return <PositionsScreen token={token} accountId={accountId} />;
}
