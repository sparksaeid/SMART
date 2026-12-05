import { useEffect } from "react";

import { hapticsEnabled } from "./haptics";

export interface TelegramBackButton {
  show(): void;
  hide(): void;
  onClick(callback: () => void): void;
  offClick(callback: () => void): void;
}

export interface TelegramHapticFeedback {
  impactOccurred(style: "light" | "medium" | "heavy" | "rigid" | "soft"): void;
  notificationOccurred(type: "error" | "success" | "warning"): void;
  selectionChanged(): void;
}

export interface TelegramWebApp {
  ready(): void;
  expand(): void;
  setHeaderColor?(color: string): void;
  setBackgroundColor?(color: string): void;
  enableClosingConfirmation?(): void;
  disableClosingConfirmation?(): void;
  openLink?(url: string): void;
  initData: string;
  version: string;
  colorScheme: "light" | "dark";
  themeParams: Record<string, string>;
  BackButton: TelegramBackButton;
  HapticFeedback?: TelegramHapticFeedback;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

export function getTelegramWebApp(): TelegramWebApp | null {
  if (typeof window === "undefined") {
    return null;
  }
  return window.Telegram?.WebApp ?? null;
}

function supports(app: TelegramWebApp, minimum: string): boolean {
  const [major = 0, minor = 0] = app.version.split(".").map(Number);
  const [requiredMajor = 0, requiredMinor = 0] = minimum.split(".").map(Number);
  return major > requiredMajor || (major === requiredMajor && minor >= requiredMinor);
}

export function initTelegram(): void {
  const app = getTelegramWebApp();
  if (!app) {
    return;
  }
  app.ready();
  app.expand();
  if (supports(app, "6.1")) {
    app.setHeaderColor?.("#0a0d14");
    app.setBackgroundColor?.("#0a0d14");
  }
}

export function openExternalLink(url: string): void {
  const app = getTelegramWebApp();
  if (app && supports(app, "6.1") && app.openLink) {
    app.openLink(url);
    return;
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

export function hapticImpact(style: "light" | "medium" | "heavy" = "light"): void {
  const app = getTelegramWebApp();
  if (app && supports(app, "6.1") && hapticsEnabled()) {
    app.HapticFeedback?.impactOccurred(style);
  }
}

export function useTelegramBackButton(visible: boolean, onBack: () => void): void {
  useEffect(() => {
    const app = getTelegramWebApp();
    if (!app || !supports(app, "6.1")) {
      return;
    }
    const backButton = app.BackButton;
    if (visible) {
      backButton.show();
    } else {
      backButton.hide();
    }
    backButton.onClick(onBack);
    return () => {
      backButton.offClick(onBack);
      backButton.hide();
    };
  }, [onBack, visible]);
}
