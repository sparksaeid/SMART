/** Settings, about and data-rights contracts. */

import type { Language } from "../../lib/i18n";
import type { NumberFormat } from "../../lib/numberFormat";
import type { Theme } from "../../lib/theme";
import type { NotificationPreferences } from "../notifications/types";

export interface AppSettings {
  language: Language;
  timezone: string;
  theme: Theme;
  haptics_enabled: boolean;
  number_format: NumberFormat;
  notifications: NotificationPreferences;
}

export interface SettingsUpdate {
  language?: Language;
  timezone?: string;
  theme?: Theme;
  haptics_enabled?: boolean;
  number_format?: NumberFormat;
}

export interface AboutInfo {
  version: string;
  docs_url: string;
  support_url: string;
  legal: string;
}

export interface SettingsClient {
  get(token: string): Promise<AppSettings>;
  update(token: string, update: SettingsUpdate): Promise<AppSettings>;
  exportData(token: string, format: "json" | "csv"): Promise<Blob>;
  deleteAccount(token: string): Promise<void>;
  about(language?: Language): Promise<AboutInfo>;
}
