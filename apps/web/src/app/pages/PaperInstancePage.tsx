/** Route wrapper for paper instance detail. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { PaperDetail } from "../../features/instances/PaperDetail";
import { paperClient } from "../../features/instances/client";

export function PaperInstancePage() {
  const { token } = useAuth();
  const { instanceId } = useParams<{ instanceId: string }>();
  if (!token || !instanceId) {
    return null;
  }
  return <PaperDetail client={paperClient} token={token} instanceId={instanceId} />;
}
