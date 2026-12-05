/** Number display preference: locale digits or Latin digits. */

export type NumberFormat = "locale" | "latin";

const STORAGE_KEY = "smart.numberFormat";

export function setNumberFormat(value: NumberFormat): void {
  window.localStorage.setItem(STORAGE_KEY, value);
}

export function numberFormat(): NumberFormat {
  return window.localStorage.getItem(STORAGE_KEY) === "latin" ? "latin" : "locale";
}
