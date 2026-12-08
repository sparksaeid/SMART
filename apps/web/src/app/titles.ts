/** Maps the current path to the shell header translation key. */

const TITLES: Record<string, string> = {
  "/": "shell.tabs.home",
  "/accounts": "accounts.listTitle",
  "/accounts/add": "accounts.addTitle",
  "/positions": "shell.tabs.positions",
  "/strategies": "shell.tabs.strategies",
  "/backtest": "shell.tabs.backtest",
  "/more": "shell.tabs.more",
  "/notifications": "notifications.title",
  "/notifications/preferences": "notifications.preferencesTitle",
  "/settings": "settings.title",
  "/settings/about": "settings.aboutTitle",
};

export function titleKey(pathname: string): string {
  const exact = TITLES[pathname];
  if (exact) {
    return exact;
  }
  if (pathname.startsWith("/accounts/")) {
    if (pathname.endsWith("/history")) {
      return "history.title";
    }
    if (pathname.endsWith("/positions")) {
      return "positions.title";
    }
    if (pathname.endsWith("/stats")) {
      return "stats.screenTitle";
    }
    return "accounts.detailTitle";
  }
  if (pathname.startsWith("/instances/")) {
    return pathname.endsWith("/version") ? "versioning.screenTitle" : "paper.screenTitle";
  }
  if (pathname.startsWith("/backtest/")) {
    return "shell.tabs.backtest";
  }
  if (pathname.startsWith("/strategies/")) {
    return "shell.tabs.strategies";
  }
  if (pathname.startsWith("/notifications/")) {
    return "notifications.title";
  }
  if (pathname.startsWith("/settings/")) {
    return "settings.title";
  }
  return "shell.tabs.home";
}
