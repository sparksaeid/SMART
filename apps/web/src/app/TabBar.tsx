import { FlaskConical, House, Layers, Ellipsis, Wallet } from "lucide-react";
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router-dom";

import { cx } from "../lib/cx";
import { hapticImpact } from "../lib/telegram";

const TABS = [
  { to: "/", key: "home", Icon: House, end: true },
  { to: "/positions", key: "positions", Icon: Wallet, end: false },
  { to: "/strategies", key: "strategies", Icon: Layers, end: false },
  { to: "/backtest", key: "backtest", Icon: FlaskConical, end: false },
  { to: "/more", key: "more", Icon: Ellipsis, end: false },
] as const;

export function TabBar() {
  const { t } = useTranslation();

  return (
    <nav
      aria-label={t("shell.navigation")}
      className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface-1 pb-[env(safe-area-inset-bottom)]"
    >
      <div className="mx-auto flex min-h-16 w-full max-w-[430px] items-stretch justify-around px-2">
        {TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            onClick={() => hapticImpact("light")}
            className={({ isActive }) =>
              cx(
                "flex min-h-16 flex-1 flex-col items-center justify-center gap-1 text-caption font-medium transition-colors duration-200",
                isActive ? "text-accent" : "text-ink-3 hover:text-ink-2",
              )
            }
          >
            <tab.Icon size={22} aria-hidden />
            <span>{t(`shell.tabs.${tab.key}`)}</span>
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
