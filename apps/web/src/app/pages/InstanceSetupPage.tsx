/** Route wrapper for instance setup. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { InstanceSetup } from "../../features/strategies/InstanceSetup";
import { strategiesClient } from "../../features/strategies/client";

export function InstanceSetupPage() {
  const { token } = useAuth();
  const { key, version } = useParams<{ key: string; version: string }>();
  if (!token || !key || !version) {
    return null;
  }
  return (
    <InstanceSetup client={strategiesClient} token={token} strategyKey={key} version={version} />
  );
}
