/** Route wrapper for notification preferences. */

import { useAuth } from "../auth/AuthContext";
import { notificationClient } from "./client";
import { NotificationPreferencesScreen } from "./NotificationPreferencesScreen";

export function NotificationPreferencesPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <NotificationPreferencesScreen client={notificationClient} token={token} />;
}
