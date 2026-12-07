/** Route wrapper for the economic calendar. */

import { useAuth } from "../../features/auth/AuthContext";
import { NewsScreen } from "../../features/news/NewsScreen";
import { newsClient } from "../../features/news/client";

export function NewsPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <NewsScreen client={newsClient} token={token} />;
}
