import { ArrowLeft, Bell } from "lucide-react";
import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Outlet, useLocation, useNavigate } from "react-router-dom";

import { LanguageSwitch } from "../design/LanguageSwitch";
import { IconButton } from "../design/primitives/IconButton";
import type { Language } from "../lib/i18n";
import { useTelegramBackButton } from "../lib/telegram";
import { useDirection } from "../lib/useDirection";
import { TabBar } from "./TabBar";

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

function titleKey(pathname: string): string {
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
      return "stats.title";
    }
    return "accounts.detailTitle";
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

export function Shell() {
  const { t, i18n } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const isRoot = location.pathname === "/";

  useDirection(language);
  const onBack = useCallback(() => navigate(-1), [navigate]);
  useTelegramBackButton(!isRoot, onBack);

  return (
    <div className="min-h-screen bg-bg text-ink-1">
      <header className="sticky top-0 z-header border-b border-line bg-bg">
        <div className="mx-auto flex min-h-16 w-full max-w-[430px] items-center gap-2 px-4">
          {!isRoot && (
            <IconButton label={t("shell.back")} onClick={onBack}>
              <ArrowLeft className="rtl:-scale-x-100" size={20} aria-hidden />
            </IconButton>
          )}
          <h1 className="min-w-0 flex-1 truncate text-title text-ink-1">
            {t(titleKey(location.pathname))}
          </h1>
          {location.pathname.split("/").filter(Boolean).length <= 1 &&
            !location.pathname.startsWith("/notifications") &&
            !location.pathname.startsWith("/settings") && (
              <IconButton
                label={t("notifications.title")}
                onClick={() => navigate("/notifications")}
              >
                <Bell size={20} aria-hidden />
              </IconButton>
            )}
          <LanguageSwitch />
        </div>
      </header>

      <main className="mx-auto w-full max-w-[430px] px-4 pb-28 pt-4">
        <Outlet />
      </main>

      <TabBar />
    </div>
  );
}
