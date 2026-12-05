import { CalendarDays, CircleQuestionMark, Newspaper, Settings, UserRound } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "../../design/primitives/Badge";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";

const ROWS = [
  { key: "accounts", Icon: UserRound },
  { key: "news", Icon: Newspaper },
  { key: "sessions", Icon: CalendarDays },
  { key: "settings", Icon: Settings },
  { key: "help", Icon: CircleQuestionMark },
] as const;

export function MorePage() {
  const { t } = useTranslation();

  return (
    <Card padded={false} className="px-4">
      {ROWS.map(({ key, Icon }) => (
        <ListRow
          key={key}
          title={t(`shell.more.${key}`)}
          subtitle={t(`shell.more.${key}Hint`)}
          leading={
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-surface-2 text-ink-2">
              <Icon size={18} aria-hidden />
            </span>
          }
          trailing={<Badge tone="neutral">{t("shell.soon")}</Badge>}
        />
      ))}
    </Card>
  );
}
