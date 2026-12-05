/** Route wrapper for the notification center. */

import { useAuth } from "../auth/AuthContext";
import { notificationClient } from "./client";
import { NotificationsScreen } from "./NotificationsScreen";

export function NotificationsPage() {
  const { token, user } = useAuth();
  if (!token) {
    return null;
  }
  return (
    <NotificationsScreen
      client={notificationClient}
      token={token}
      timezone={user?.timezone ?? "UTC"}
    />
  );
}
