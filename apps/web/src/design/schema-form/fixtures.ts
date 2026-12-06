import type { ParamsSchema, SchemaPreset } from "./types";

export const TEST_SCHEMA: ParamsSchema = {
  type: "object",
  required: ["fast_ema", "note"],
  properties: {
    fast_ema: {
      type: "integer",
      default: 20,
      minimum: 2,
      maximum: 200,
      "x-ui": "number",
      "x-i18n": {
        en: { title: "Fast EMA", description: "Fast moving average." },
        fa: { title: "EMA سریع", description: "میانگین متحرک سریع." },
      },
    },
    risk: {
      type: "number",
      default: 1,
      minimum: 0.1,
      maximum: 5,
      "x-step": 0.1,
      "x-ui": "slider",
      "x-unit": "%",
      "x-i18n": {
        en: { title: "Risk", description: "Account risk per trade." },
        fa: { title: "ریسک", description: "ریسک حساب در هر معامله." },
      },
    },
    enabled: {
      type: "boolean",
      default: true,
      "x-ui": "switch",
      "x-i18n": {
        en: { title: "Enabled", description: "Enable the strategy." },
        fa: { title: "فعال", description: "استراتژی را فعال کن." },
      },
    },
    direction: {
      type: "string",
      enum: ["long", "short", "both"],
      default: "both",
      "x-ui": "segmented",
      "x-enum-i18n": {
        en: { long: "Long", short: "Short", both: "Both" },
        fa: { long: "خرید", short: "فروش", both: "هردو" },
      },
      "x-i18n": {
        en: { title: "Direction", description: "Allowed side." },
        fa: { title: "جهت", description: "جهت مجاز." },
      },
    },
    mode: {
      type: "string",
      enum: ["balanced", "aggressive"],
      default: "balanced",
      "x-ui": "select",
      "x-i18n": {
        en: { title: "Mode", description: "Risk mode." },
        fa: { title: "حالت", description: "حالت ریسک." },
      },
    },
    symbols: {
      type: "array",
      items: { type: "string", enum: ["EURUSD", "XAUUSD"] },
      default: ["EURUSD"],
      "x-ui": "chips",
      "x-i18n": {
        en: { title: "Symbols", description: "Trading symbols." },
        fa: { title: "نمادها", description: "نمادهای معاملاتی." },
      },
    },
    session: {
      type: "object",
      default: { start: "08:00", end: "17:00" },
      "x-ui": "time_range",
      "x-i18n": {
        en: { title: "Session", description: "Trading window." },
        fa: { title: "سشن", description: "بازه‌ی معاملاتی." },
      },
    },
    note: {
      type: "string",
      default: "hello",
      "x-ui": "text",
      "x-i18n": {
        en: { title: "Note", description: "Optional comment." },
        fa: { title: "یادداشت", description: "توضیح اختیاری." },
      },
    },
  },
};

export const TEST_PRESETS: SchemaPreset[] = [
  {
    name: "Aggressive",
    values: { fast_ema: 10, risk: 2, direction: "short" },
  },
];
