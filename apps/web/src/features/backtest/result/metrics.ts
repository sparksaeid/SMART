/** Metric parsing and display helpers for the result screen. */

import { formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";

export function toNumber(value: unknown): number | null {
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : null;
  }
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

export function money(value: number | null, language: Language): string {
  return value === null ? "—" : `${formatNumber(value, language)} USD`;
}

export function signedMoney(value: number | null, language: Language): string {
  if (value === null) {
    return "—";
  }
  return `${value > 0 ? "+" : ""}${formatNumber(value, language)} USD`;
}

export function percent(value: number | null, language: Language, signed = false): string {
  if (value === null) {
    return "—";
  }
  const prefix = signed && value > 0 ? "+" : "";
  return `${prefix}${formatNumber(value, language)}%`;
}

export function ratio(value: number | null, language: Language): string {
  return value === null ? "—" : formatNumber(value, language);
}
