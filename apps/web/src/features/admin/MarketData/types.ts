/** Admin market data contracts. */

export interface CoverageRange {
  start: string;
  end: string;
}

export interface CoverageItem {
  broker: string;
  symbol: string;
  timeframe: string;
  ranges: CoverageRange[];
  rows: number;
  quality_flags: string[];
  data_version: string;
  last_sync: string | null;
}

export interface CoverageMap {
  items: CoverageItem[];
  generated_at: string;
}

export interface QualityIssue {
  code: string;
  start: string;
  end: string;
  count: number;
  detail: string;
}

export interface QualityReport {
  symbol: string;
  timeframe: string;
  start: string;
  end: string;
  rows: number;
  ok: boolean;
  issues: QualityIssue[];
  data_version: string | null;
}

export interface ResyncResult {
  symbol: string;
  timeframe: string;
  written: number;
  total_rows: number;
  data_version: string;
  quality_flags: string[];
}

export interface CsvImportResult {
  symbol: string;
  timeframe: string;
  rows: number;
  start: string;
  end: string;
  provenance: string;
}

export interface DataQuery {
  symbol: string;
  timeframe: string;
  start: string;
  end: string;
}

export interface AdminDataClient {
  coverage(token: string): Promise<CoverageMap>;
  quality(token: string, query: DataQuery): Promise<QualityReport>;
  resync(token: string, query: DataQuery): Promise<ResyncResult>;
  importCsv(
    token: string,
    symbol: string,
    timeframe: string,
    csv: string,
  ): Promise<CsvImportResult>;
}
