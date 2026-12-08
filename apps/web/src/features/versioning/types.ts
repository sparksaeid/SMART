/** Update card and version history contracts. */

export type ChangeKind = "added" | "removed" | "changed";

export interface ParamChange {
  key: string;
  kind: ChangeKind;
  old_key: string | null;
  old: unknown;
  new: unknown;
}

export interface UpdateCard {
  available: boolean;
  breaking: boolean;
  current_version: string;
  latest_version: string | null;
  latest_version_id: string | null;
  changelog_en: string;
  changelog_fa: string;
  changes: ParamChange[];
  reason: string;
}

export interface VersionHistoryItem {
  action: string;
  from_version: string | null;
  to_version: string;
  from_params: Record<string, unknown>;
  to_params: Record<string, unknown>;
  created_at: string;
}

export interface CompareVersionsPeriod {
  start: string;
  end: string;
}

export interface CompareVersionsResult {
  current_run_id: string;
  candidate_run_id: string;
  current_cached: boolean;
  candidate_cached: boolean;
}

export interface VersioningClient {
  update(token: string, instanceId: string): Promise<UpdateCard>;
  history(token: string, instanceId: string): Promise<{ items: VersionHistoryItem[] }>;
  upgrade(token: string, instanceId: string, versionId: string): Promise<unknown>;
  rollback(token: string, instanceId: string): Promise<unknown>;
  compareVersions(
    token: string,
    instanceId: string,
    period?: CompareVersionsPeriod,
  ): Promise<CompareVersionsResult>;
}
