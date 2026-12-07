import type { LucideIcon } from "lucide-react";
import {
  CalendarDays,
  CircleQuestionMark,
  Newspaper,
  Settings,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Badge } from "../../design/primitives/Badge";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";

const ROWS: { key: string; Icon: LucideIcon; path?: string }[] = [
  { key: "accounts", Icon: UserRound, path: "/accounts" },
  { key: "news", Icon: Newspaper, path: "/news" },
  { key: "sessions", Icon: CalendarDays, path: "/sessions" },
  { key: "risk", Icon: ShieldCheck, path: "/risk" },
  { key: "settings", Icon: Settings, path: "/settings" },
  { key: "help", Icon: CircleQuestionMark },
];

export function MorePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <Card padded={false} className="px-4">
      {ROWS.map(({ key, Icon, path }) => (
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
