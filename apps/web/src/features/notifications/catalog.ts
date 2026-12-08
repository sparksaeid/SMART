/** Icons and grouping for notification types. */

import {
  FlaskConical,
  Megaphone,
  Newspaper,
  PauseCircle,
  ShieldAlert,
  Sparkles,
  Square,
  TrendingDown,
  TrendingUp,
  Wifi,
  WifiOff,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import type { NotificationType } from "./types";

export const TYPE_ICONS: Record<NotificationType, LucideIcon> = {
  backtest_finished: FlaskConical,
  backtest_failed: FlaskConical,
  position_opened: TrendingUp,
  position_closed: TrendingDown,
  risk_guard_triggered: ShieldAlert,
  instance_paused: PauseCircle,
  instance_stopped: Square,
  version_force_stopped: PauseCircle,
  platform_emergency_stop: ShieldAlert,
  connection_lost: WifiOff,
  connection_restored: Wifi,
  news_protection: Newspaper,
  strategy_version_available: Sparkles,
  admin_broadcast: Megaphone,
};

export const TYPE_GROUPS: { key: string; types: NotificationType[] }[] = [
  {
    key: "trading",
    types: ["position_opened", "position_closed", "risk_guard_triggered"],
  },
  {
    key: "system",
    types: [
      "connection_lost",
      "connection_restored",
      "instance_paused",
      "instance_stopped",
      "version_force_stopped",
      "platform_emergency_stop",
      "news_protection",
    ],
  },
  {
    key: "product",
    types: [
      "backtest_finished",
      "backtest_failed",
      "strategy_version_available",
      "admin_broadcast",
    ],
  },
];

export const CRITICAL_TYPES: NotificationType[] = [
  "risk_guard_triggered",
  "instance_stopped",
  "version_force_stopped",
  "platform_emergency_stop",
  "connection_lost",
];
