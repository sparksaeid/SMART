/** Route wrapper for strategy detail and version history. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { Detail } from "../../features/strategies/Detail";
import { strategiesClient } from "../../features/strategies/client";

export function StrategyDetailPage() {
  const { token } = useAuth();
  const { key } = useParams<{ key: string }>();
  if (!token || !key) {
    return null;
  }
  return <Detail client={strategiesClient} token={token} strategyKey={key} />;
}
