/** Local haptics preference; the server value is applied on the settings screen. */

const STORAGE_KEY = "smart.haptics";

export function setHapticsEnabled(enabled: boolean): void {
  window.localStorage.setItem(STORAGE_KEY, enabled ? "1" : "0");
}

export function hapticsEnabled(): boolean {
  return window.localStorage.getItem(STORAGE_KEY) !== "0";
}
