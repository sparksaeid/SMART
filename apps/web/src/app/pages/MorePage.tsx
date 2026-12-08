import type { LucideIcon } from "lucide-react";
import {
  CalendarDays,
  CircleQuestionMark,
  Database,
  HardDrive,
  Newspaper,
  ScrollText,
  Settings,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Badge } from "../../design/primitives/Badge";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { useAuth } from "../../features/auth/AuthContext";

const ROWS: { key: string; Icon: LucideIcon; path?: string }[] = [
  { key: "accounts", Icon: UserRound, path: "/accounts" },
  { key: "news", Icon: Newspaper, path: "/news" },
  { key: "sessions", Icon: CalendarDays, path: "/sessions" },
  { key: "risk", Icon: ShieldCheck, path: "/risk" },
  { key: "settings", Icon: Settings, path: "/settings" },
  { key: "help", Icon: CircleQuestionMark },
];

const ADMIN_ROWS: { key: string; Icon: LucideIcon; path?: string }[] = [
  {
    key: "adminStrategies",
    Icon: Database,
    path: "/admin/strategies",
  },
  {
    key: "adminData",
    Icon: HardDrive,
    path: "/admin/data",
  },
  {
    key: "adminNews",
    Icon: Newspaper,
    path: "/admin/news",
  },
  {
    key: "adminLogs",
    Icon: ScrollText,
    path: "/admin/logs",
  },
];

export function MorePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const rows = user?.role === "admin" ? [...ROWS, ...ADMIN_ROWS] : ROWS;

  return (
    <Card padded={false} className="px-4">
      {rows.map(({ key, Icon, path }) => (
        <ListRow
          key={key}
          title={t(`shell.more.${key}`)}
          subtitle={t(`shell.more.${key}Hint`)}
          leading={
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-surface-2 text-ink-2">
              <Icon size={18} aria-hidden />
            </span>
          }
          trailing={path ? undefined : <Badge tone="neutral">{t("shell.soon")}</Badge>}
          onClick={path ? () => navigate(path) : undefined}
        />
      ))}
    </Card>
  );
}
