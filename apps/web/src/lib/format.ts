import type { Language } from "./i18n";
import { numberFormat } from "./numberFormat";

const LOCALES: Record<Language, string> = {
  en: "en-US",
  fa: "fa-IR",
};

function digitLocale(language: Language): string {
  return numberFormat() === "latin" ? "en-US" : LOCALES[language];
}

export function formatNumber(value: number, language: Language): string {
  return new Intl.NumberFormat(digitLocale(language), { maximumFractionDigits: 2 }).format(value);
}

export function formatDate(value: Date, language: Language): string {
  return new Intl.DateTimeFormat(LOCALES[language], {
    dateStyle: "medium",
    timeZone: "UTC",
  }).format(value);
}

export function formatDateTime(value: Date, language: Language, timeZone = "UTC"): string {
  return new Intl.DateTimeFormat(LOCALES[language], {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone,
  }).format(value);
}

export function formatTimeOfDay(value: string, language: Language): string {
  const [rawHours = "0", rawMinutes = "0"] = value.split(":");
  const formatter = new Intl.NumberFormat(digitLocale(language), {
    minimumIntegerDigits: 2,
    useGrouping: false,
  });
  return `${formatter.format(Number(rawHours))}:${formatter.format(Number(rawMinutes))}`;
}
