/** Admin instance operations contracts. */

export interface AdminInstance {
  id: string;
  name: string;
  user_id: string;
  telegram_id: number;
  username: string | null;
  strategy_key: string;
  version: string;
  mode: string;
  status: string;
  paper_status: string;
  symbols: string[];
  timeframe: string;
  risk_pause_reason: string | null;
  created_at: string;
}

export interface AdminInstanceList {
  items: AdminInstance[];
  total: number;
  limit: number;
  offset: number;
}

export interface Maintenance {
  enabled: boolean;
  message_en: string;
  message_fa: string;
  updated_at: string | null;
}

export interface AdminInstancesClient {
  list(token: string, mode: string, status: string): Promise<AdminInstanceList>;
  pause(token: string, instanceId: string, reason: string): Promise<unknown>;
  stop(token: string, instanceId: string, reason: string): Promise<unknown>;
  globalStop(token: string, confirmation: string): Promise<{ stopped: number }>;
  maintenance(token: string): Promise<Maintenance>;
  setMaintenance(token: string, enabled: boolean): Promise<Maintenance>;
}
