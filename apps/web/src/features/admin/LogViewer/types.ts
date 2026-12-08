/** Admin log and audit contracts. */

export interface LogEntry {
  timestamp: string | null;
  level: string | null;
  event: string | null;
  request_id: string | null;
  user_id: string | null;
  data: Record<string, unknown>;
}

export interface LogPage {
  items: LogEntry[];
  total: number;
  limit: number;
  offset: number;
}

export interface AuditEntry {
  id: string;
  actor_id: string | null;
  action: string;
  entity: string;
  entity_id: string | null;
  diff: Record<string, unknown>;
  request_id: string | null;
  ip: string | null;
  created_at: string;
}

export interface AuditPage {
  items: AuditEntry[];
  total: number;
  limit: number;
  offset: number;
}

export interface LogFilters {
  request_id?: string;
  user_id?: string;
  level?: string;
  q?: string;
  limit?: number;
  offset?: number;
}

export interface AuditFilters {
  actor_id?: string;
  action?: string;
  entity?: string;
  request_id?: string;
  limit?: number;
  offset?: number;
}

export interface AdminLogsClient {
  logs(token: string, filters: LogFilters): Promise<LogPage>;
  audit(token: string, filters: AuditFilters): Promise<AuditPage>;
}
