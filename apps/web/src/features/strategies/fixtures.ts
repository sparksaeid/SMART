import type { CatalogItem, StrategyDetail, VersionDetail } from "./types";

export const ITEM: CatalogItem = {
  key: "smart",
  name: "Smart",
  description: "EMA crossover strategy with ATR risk management.",
  version: "1.1.0",
  min_engine_version: "1.0.0",
  published_at: "2026-12-06T12:00:00Z",
};

const SCHEMA: VersionDetail["params_schema"] = {
  type: "object",
  required: ["lookback"],
  properties: {
    lookback: {
      type: "integer",
      default: 20,
      minimum: 1,
      maximum: 100,
      "x-ui": "number",
      "x-i18n": {
        en: { title: "Lookback", description: "Bars." },
        fa: { title: "بازه", description: "کندل‌ها." },
      },
    },
    enabled: {
      type: "boolean",
      default: true,
      "x-ui": "switch",
      "x-i18n": {
        en: { title: "Enabled", description: "Enable entries." },
        fa: { title: "فعال", description: "ورودها را فعال کن." },
      },
    },
  },
};

export function versionDetail(overrides: Partial<VersionDetail> = {}): VersionDetail {
  return {
    key: "smart",
    name: "Smart",
    version: "1.1.0",
    changelog: { en: "Latest changes.", fa: "آخرین تغییرها." },
    params_schema: SCHEMA,
    defaults: { lookback: 20, enabled: true },
    min_engine_version: "1.0.0",
    content_hash: "sha256:" + "a".repeat(64),
    published_at: "2026-12-06T12:00:00Z",
    disclaimer: "Trading leveraged products can lose all of your capital.",
    ...overrides,
  };
}

export const DETAIL: StrategyDetail = {
  key: "smart",
  name: "Smart",
  description: "EMA crossover strategy with ATR risk management.",
  versions: [
    {
      version: "1.1.0",
      min_engine_version: "1.0.0",
      published_at: "2026-12-06T12:00:00Z",
    },
    {
      version: "1.0.0",
      min_engine_version: "1.0.0",
      published_at: "2026-12-05T12:00:00Z",
    },
  ],
  latest: versionDetail(),
};
