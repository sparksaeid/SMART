import type { Language } from "./i18n";

const LOCALES: Record<Language, string> = {
  en: "en-US",
  fa: "fa-IR",
};

export function formatNumber(value: number, language: Language): string {
  return new Intl.NumberFormat(LOCALES[language], { maximumFractionDigits: 2 }).format(value);
}

export function formatDate(value: Date, language: Language): string {
  return new Intl.DateTimeFormat(LOCALES[language], {
    dateStyle: "medium",
    timeZone: "UTC",
  }).format(value);
}
