/** Economic calendar API contracts. */

export type Impact = "low" | "medium" | "high";

export interface NewsEvent {
  id: string;
  event_id: string;
  time_utc: string;
  currency: string;
  impact: Impact;
  title: string;
  forecast: string | null;
  previous: string | null;
  actual: string | null;
  revision: number;
  affects: boolean;
}

export interface NewsHealth {
  status: "healthy" | "stale" | "degraded";
  event_count: number;
  last_attempt_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export interface NewsQuery {
  from: string;
  to: string;
  currency?: string;
  impact?: Impact;
  affectsOnly?: boolean;
}

export interface NewsClient {
  list(token: string, query: NewsQuery): Promise<{ items: NewsEvent[] }>;
  health(token: string): Promise<NewsHealth>;
}
