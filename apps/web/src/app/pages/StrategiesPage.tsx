/** Route wrapper for the published strategy catalog. */

import { useAuth } from "../../features/auth/AuthContext";
import { Catalog } from "../../features/strategies/Catalog";
import { strategiesClient } from "../../features/strategies/client";

export function StrategiesPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <Catalog client={strategiesClient} token={token} />;
}
