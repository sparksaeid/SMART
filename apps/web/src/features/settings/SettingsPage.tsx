/** Route wrapper for app settings. */

import { useAuth } from "../auth/AuthContext";
import { settingsClient } from "./client";
import { SettingsScreen } from "./SettingsScreen";

export function SettingsPage() {
  const { token, updateUser } = useAuth();
  if (!token) {
    return null;
  }
  return <SettingsScreen client={settingsClient} token={token} onUserUpdated={updateUser} />;
}
