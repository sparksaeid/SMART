/** Notification center and preference contracts. */

export type NotificationType =
  | "backtest_finished"
  | "backtest_failed"
  | "position_opened"
  | "position_closed"
  | "risk_guard_triggered"
  | "instance_paused"
  | "instance_stopped"
  | "version_force_stopped"
  | "platform_emergency_stop"
  | "connection_lost"
  | "connection_restored"
  | "news_protection"
  | "strategy_version_available"
  | "admin_broadcast";

export interface AppNotification {
  id: string;
  type: NotificationType;
  payload: Record<string, unknown>;
  created_at: string;
  deliver_after: string | null;
  read_at: string | null;
}

export interface NotificationList {
  items: AppNotification[];
  unread_count: number;
}

export interface NotificationPreferences {
  types: Record<NotificationType, boolean>;
  quiet_hours_enabled: boolean;
  quiet_hours_start: string | null;
  quiet_hours_end: string | null;
}

export interface NotificationPreferencesUpdate {
  types?: Partial<Record<NotificationType, boolean>>;
  quiet_hours_enabled?: boolean;
  quiet_hours_start?: string;
  quiet_hours_end?: string;
}

export interface NotificationClient {
  list(token: string): Promise<NotificationList>;
  markRead(token: string, notificationId: string): Promise<AppNotification>;
  markAllRead(token: string): Promise<{ updated: number }>;
  getPreferences(token: string): Promise<NotificationPreferences>;
  updatePreferences(
    token: string,
    update: NotificationPreferencesUpdate,
  ): Promise<NotificationPreferences>;
}
