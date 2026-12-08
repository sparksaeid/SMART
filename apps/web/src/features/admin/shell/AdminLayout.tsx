/** Desktop-first admin shell with a persistent sidebar. */

import {
  BarChart3,
  Database,
  Flag,
  Newspaper,
  ScrollText,
  Server,
  ShieldAlert,
  Users,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { NavLink, Outlet } from "react-router-dom";

import { cx } from "../../../lib/cx";

const NAV = [
  { key: "dashboard", path: "/admin", icon: BarChart3, end: true },
  { key: "users", path: "/admin/users", icon: Users },
  { key: "instances", path: "/admin/instances", icon: Server },
  { key: "strategies", path: "/admin/strategies", icon: Database },
  { key: "data", path: "/admin/data", icon: Server },
  { key: "news", path: "/admin/news", icon: Newspaper },
  { key: "logs", path: "/admin/logs", icon: ScrollText },
  { key: "flags", path: "/admin/flags", icon: Flag },
];

export function AdminLayout() {
  const { t } = useTranslation();
  return (
    <div className="mx-auto grid w-full max-w-7xl gap-4 md:grid-cols-[220px_1fr]">
      <aside className="md:sticky md:top-4 md:self-start">
        <div className="mb-3 flex items-center gap-2 px-1">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-soft text-accent">
            <ShieldAlert size={18} aria-hidden />
          </span>
          <div>
            <p className="text-body font-semibold text-ink-1">{t("admin.shell.title")}</p>
            <p className="text-caption text-ink-3">{t("admin.shell.subtitle")}</p>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto pb-2 md:flex-col md:overflow-visible">
          {NAV.map(({ key, path, icon: Icon, end }) => (
            <NavLink
              key={key}
              to={path}
              end={end}
              className={({ isActive }) =>
                cx(
                  "flex min-h-11 shrink-0 items-center gap-2 rounded-input px-3 text-body transition-colors",
                  isActive
                    ? "bg-accent-soft font-semibold text-accent"
                    : "text-ink-2 hover:bg-surface-2 hover:text-ink-1",
                )
              }
            >
              <Icon size={17} aria-hidden />
              {t(`admin.shell.nav.${key}`)}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="min-w-0">
        <Outlet />
      </main>
    </div>
  );
}
