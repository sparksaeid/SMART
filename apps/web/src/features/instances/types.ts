/** Paper instance detail, stream and control contracts. */

import type { Language } from "../strategies/types";

export type PaperStatus = "running" | "paused" | "stopped";
export type StreamStatus = "connecting" | "open" | "reconnecting" | "idle";

export interface InstanceDetail {
  id: string;
  name: string;
  strategy_key: string;
  version: string;
  symbols: string[];
  timeframe: string;
  status: string;
  mode: string;
  paper_status: PaperStatus;
  virtual_balance: string;
  paper_started_at: string | null;
  created_at: string;
}

export interface InstanceState {
  id: string;
  name: string;
  status: string;
  mode: string;
  paper_status: PaperStatus;
  virtual_balance: string;
  paper_started_at: string | null;
  flatten_requested?: boolean;
}

export interface InstancePosition {
  symbol: string;
  side: "buy" | "sell";
  volume: string;
  open_price: string;
  open_time: string;
}

export interface InstanceDecision {
  id: string;
  type: string;
  message: string;
  created_at: string;
}

export interface InstanceUpdate {
  type: "instance";
  id: string;
  mode: string;
  status: string;
  paper_status: PaperStatus;
  virtual_balance: string;
  balance: string;
  equity: string;
  positions: InstancePosition[];
  decisions: InstanceDecision[];
  as_of: string;
}

export interface InstanceEvent {
  id: string;
  type: string;
  message: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface InstanceEventList {
  items: InstanceEvent[];
}

export interface ChecklistItem {
  key: string;
  en: string;
  fa: string;
}

export interface LiveEligibility {
  eligible: boolean;
  paper_days: number;
  remaining_days: number;
  missing_items: string[];
  checklist_version: string;
  checklist_accepted: boolean;
  risk_disclosure_accepted: boolean;
  checklist: ChecklistItem[];
}

export type PaperAction = "start" | "pause" | "stop";
export type EmergencyMode = "pause" | "flatten";

export interface PaperClient {
  get(token: string, id: string): Promise<InstanceDetail>;
  events(token: string, id: string, language: Language): Promise<InstanceEventList>;
  control(token: string, id: string, action: PaperAction): Promise<InstanceState>;
  eligibility(token: string, id: string): Promise<LiveEligibility>;
  acceptChecklist(token: string, id: string, version: string): Promise<LiveEligibility>;
  emergencyStop(
    token: string,
    id: string,
    mode: EmergencyMode,
    holdMs: number,
  ): Promise<InstanceState>;
}
