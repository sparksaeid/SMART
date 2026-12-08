/** Admin strategy catalog contracts. */

export interface AdminStrategyVersion {
  id: string;
  version: string;
  status: "draft" | "published";
  published_at: string | null;
  changelog_en: string;
  changelog_fa: string;
  adoption: number;
  deprecated_at: string | null;
  force_stopped_at: string | null;
}

export interface AdminStrategy {
  id: string;
  key: string;
  name: string;
  description: string;
  status: string;
  versions: AdminStrategyVersion[];
}

export interface AdminStrategyList {
  items: AdminStrategy[];
}

export interface ChangelogUpdate {
  changelog_en: string;
  changelog_fa: string;
}

export interface DeprecatePayload {
  message_en: string;
  message_fa: string;
}

export type StrategyActionKind = "publish" | "deprecate" | "forceStop" | "changelog";

export interface StrategyAction {
  kind: StrategyActionKind;
  version: AdminStrategyVersion;
}

export interface AdminStrategiesClient {
  list(token: string): Promise<AdminStrategyList>;
  publish(token: string, versionId: string): Promise<{ changed: boolean }>;
  updateChangelog(token: string, versionId: string, payload: ChangelogUpdate): Promise<unknown>;
  deprecate(token: string, versionId: string, payload: DeprecatePayload): Promise<unknown>;
  forceStop(token: string, versionId: string): Promise<{ stopped: number }>;
}
