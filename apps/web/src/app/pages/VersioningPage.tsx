/** Route wrapper for instance versioning. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { VersioningScreen } from "../../features/versioning/VersioningScreen";
import { versioningClient } from "../../features/versioning/client";

export function VersioningPage() {
  const { token } = useAuth();
  const { instanceId } = useParams<{ instanceId: string }>();
  if (!token || !instanceId) {
    return null;
  }
  return <VersioningScreen client={versioningClient} token={token} instanceId={instanceId} />;
}
