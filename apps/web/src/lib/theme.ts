/** Global theme preference (auto/dark/light) with system-follow support. */

export type Theme = "auto" | "dark" | "light";

const STORAGE_KEY = "smart.theme";

function prefersDark(): boolean {
  return (
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-color-scheme: dark)").matches
  );
}

export function applyTheme(theme: Theme): void {
  const resolved = theme === "auto" ? (prefersDark() ? "dark" : "light") : theme;
  document.documentElement.dataset.theme = resolved;
  window.localStorage.setItem(STORAGE_KEY, theme);
}

export function currentTheme(): Theme {
  const stored = window.localStorage.getItem(STORAGE_KEY);
  return stored === "dark" || stored === "light" || stored === "auto" ? stored : "auto";
}

export function initTheme(): void {
  const theme = currentTheme();
  applyTheme(theme);
  if (theme === "auto" && typeof window.matchMedia === "function") {
    window
      .matchMedia("(prefers-color-scheme: dark)")
      .addEventListener("change", () => applyTheme("auto"));
  }
}
