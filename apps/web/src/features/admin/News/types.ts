/** Admin news contracts. */

export interface AdminNewsHealth {
  status: "healthy" | "stale" | "degraded";
  provider: string;
  event_count: number;
  last_attempt_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
  stale_after_minutes: number;
}

export interface NewsSyncResult {
  status: string;
  inserted: number;
  updated: number;
  unchanged: number;
  event_count: number;
  last_success_at: string | null;
  error: string | null;
}

export interface NewsImportResult {
  inserted: number;
  updated: number;
  unchanged: number;
  rows: number;
}

export interface AdminNewsClient {
  health(token: string): Promise<AdminNewsHealth>;
  sync(token: string): Promise<NewsSyncResult>;
  importCsv(token: string, csv: string): Promise<NewsImportResult>;
}
