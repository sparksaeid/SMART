/** Deal history filters and rows. */

export interface HistoryFilters {
  start?: string;
  end?: string;
  symbol?: string;
  side?: "buy" | "sell";
  result?: "win" | "loss" | "breakeven";
  source?: "smart" | "manual" | "unknown";
  cursor?: string;
  limit?: number;
}

export interface Deal {
  deal_id: string;
  position_id: string;
  symbol: string;
  side: "buy" | "sell";
  volume: string;
  price: string;
  profit: string;
  commission: string;
  swap: string;
  entry: "in" | "out" | "inout";
  source: "smart" | "manual" | "unknown";
  result: "win" | "loss" | "breakeven";
  closed_at: string;
}

export interface HistoryPage {
  items: Deal[];
  next_cursor: string | null;
}

export interface HistoryClient {
  list(token: string, accountId: string, filters: HistoryFilters): Promise<HistoryPage>;
  exportCsv(token: string, accountId: string, filters: HistoryFilters): Promise<Blob>;
}
