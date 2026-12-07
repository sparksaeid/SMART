/** Strategy catalog, version and instance contracts. */

import type { Params, ParamsSchema } from "../../design/schema-form/types";

export interface CatalogItem {
  key: string;
  name: string;
  description: string;
  version: string;
  min_engine_version: string;
  published_at: string;
}

export interface CatalogResponse {
  items: CatalogItem[];
}

export interface VersionSummary {
  version: string;
  min_engine_version: string;
  published_at: string;
}

export interface Changelog {
  en: string;
  fa: string;
}

export interface VersionDetail {
  key: string;
  name: string;
  version: string;
  changelog: Changelog;
  params_schema: ParamsSchema;
  defaults: Params;
  min_engine_version: string;
  content_hash: string;
  published_at: string;
  disclaimer: string;
}

export interface StrategyDetail {
  key: string;
  name: string;
  description: string;
  versions: VersionSummary[];
  latest: VersionDetail;
}

export interface InstancePayload {
  strategy_key: string;
  version: string;
  params: Params;
  symbols: string[];
  timeframe: string;
  name?: string;
}

export interface StrategyInstance {
  id: string;
  name: string;
  strategy_key: string;
  version: string;
  params: Params;
  symbols: string[];
  timeframe: string;
  status: string;
  mode?: string;
  paper_status?: string;
  virtual_balance?: string;
  paper_started_at?: string | null;
  created_at: string;
}

export type Language = "en" | "fa";

export interface StrategyClient {
  list(token: string): Promise<CatalogResponse>;
  detail(token: string, key: string, language: Language): Promise<StrategyDetail>;
  version(token: string, key: string, version: string, language: Language): Promise<VersionDetail>;
  createInstance(token: string, payload: InstancePayload): Promise<StrategyInstance>;
}
