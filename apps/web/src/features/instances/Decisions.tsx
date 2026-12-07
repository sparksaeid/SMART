/** Human-readable paper decision log. */

import { AlertTriangle, CheckCircle2, CircleDot, XCircle } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { formatDateTime } from "../../lib/format";
import type { Language } from "../strategies/types";
import type { InstanceDecision } from "./types";

interface DecisionsProps {
  decisions: InstanceDecision[];
  language: Language;
}

export function Decisions({ decisions, language }: DecisionsProps) {
  const { t } = useTranslation();
  return (
    <Card className="space-y-2">
      <div>
        <h2 className="text-headline text-ink-1">{t("paper.decisions")}</h2>
        <p className="mt-1 text-caption text-ink-3">{t("paper.decisionsBody")}</p>
      </div>
      {decisions.length === 0 ? (
        <p className="py-4 text-center text-body text-ink-3">{t("paper.noDecisions")}</p>
      ) : (
        <div>
          {decisions.map((decision) => (
            <ListRow
              key={decision.id}
              leading={icon(decision.type)}
              title={decision.message}
              subtitle={formatDateTime(new Date(decision.created_at), language)}
            />
          ))}
        </div>
      )}
    </Card>
  );
}

function icon(type: string) {
  if (type === "error") {
    return <AlertTriangle size={18} className="text-negative" aria-hidden />;
  }
  if (type === "position_opened") {
    return <CheckCircle2 size={18} className="text-positive" aria-hidden />;
  }
  if (type === "position_closed") {
    return <XCircle size={18} className="text-ink-3" aria-hidden />;
  }
  return <CircleDot size={18} className="text-accent" aria-hidden />;
}
