/** Admin market data client. */

import { apiRequest } from "../../../lib/api";
import type {
  AdminDataClient,
  CoverageMap,
  CsvImportResult,
  DataQuery,
  QualityReport,
  ResyncResult,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

function queryString(query: DataQuery): string {
  const params = new URLSearchParams({
    symbol: query.symbol,
    timeframe: query.timeframe,
    start: query.start,
    end: query.end,
  });
  return params.toString();
}

export const adminDataClient: AdminDataClient = {
  coverage(token) {
    return apiRequest<CoverageMap>("/api/v1/admin/data/coverage", {
      headers: authHeaders(token),
    });
  },

  quality(token, query: DataQuery) {
    return apiRequest<QualityReport>(`/api/v1/admin/data/quality?${queryString(query)}`, {
      headers: authHeaders(token),
    });
  },

  resync(token, query: DataQuery) {
    return apiRequest<ResyncResult>("/api/v1/admin/data/resync", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(query),
    });
  },

  importCsv(token, symbol, timeframe, csv) {
    return apiRequest<CsvImportResult>("/api/v1/admin/data/import", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ symbol, timeframe, csv }),
    });
  },
};
