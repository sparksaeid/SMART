/** Live eligibility gate: running days, checklist and risk disclosure. */

import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { formatNumber } from "../../lib/format";
import type { Language } from "../strategies/types";
import type { LiveEligibility } from "./types";

interface LiveGateProps {
  eligibility: LiveEligibility;
  language: Language;
  busy: boolean;
  error: boolean;
  onAccept: () => void;
}

export function LiveGate({ eligibility, language, busy, error, onAccept }: LiveGateProps) {
  const { t } = useTranslation();
  const [checked, setChecked] = useState(false);
  const total = eligibility.paper_days + eligibility.remaining_days;
  const progress = total > 0 ? Math.min(100, (eligibility.paper_days / total) * 100) : 0;

  return (
    <Card className="space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-soft text-accent">
            <ShieldCheck size={18} aria-hidden />
          </span>
          <div>
            <h2 className="text-headline text-ink-1">{t("paper.gate.title")}</h2>
            <p className="text-caption text-ink-3">{t("paper.gate.body")}</p>
          </div>
        </div>
        <Badge tone={eligibility.eligible ? "positive" : "warning"}>
          {eligibility.eligible ? t("paper.gate.ready") : t("paper.gate.notReady")}
        </Badge>
      </div>

      <div>
        <div className="flex items-baseline justify-between gap-2 text-caption text-ink-3">
          <span>{t("paper.gate.daysTitle")}</span>
          <span dir="ltr">
            {formatNumber(eligibility.paper_days, language)} / {formatNumber(total, language)}
          </span>
        </div>
        <div
          role="progressbar"
          aria-label={t("paper.gate.daysTitle")}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(progress)}
          className="mt-1 h-2 overflow-hidden rounded-full bg-surface-3"
        >
          <div
            className="h-full rounded-full bg-accent transition-[width] duration-300"
            style={{ width: `${progress}%` }}
          />
        </div>
        {!eligibility.eligible && (
          <p className="mt-1 text-caption text-ink-2">
            {t("paper.gate.remaining", {
              value: formatNumber(eligibility.remaining_days, language),
            })}
          </p>
        )}
      </div>

      {eligibility.missing_items.length > 0 && (
        <div>
          <p className="text-caption font-semibold text-ink-2">{t("paper.gate.missing")}</p>
          <ul className="mt-1 space-y-1 text-caption text-ink-3">
            {eligibility.missing_items.map((item) => (
              <li key={item} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-warning" aria-hidden />
                <span>{t(`paper.gate.items.${item}`)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {eligibility.checklist_accepted ? (
        <Banner tone="info" title={t("paper.gate.accepted")} />
      ) : (
        <div className="space-y-3 rounded-card bg-surface-2 p-3">
          <p className="text-caption font-semibold text-ink-2">{t("paper.gate.checklist")}</p>
          <ul className="space-y-1.5 text-caption text-ink-2">
            {eligibility.checklist.map((item) => (
              <li key={item.key} className="flex gap-2">
                <span aria-hidden>•</span>
                <span>{language === "fa" ? item.fa : item.en}</span>
              </li>
            ))}
          </ul>
          <label className="flex cursor-pointer items-start gap-2 text-caption text-ink-2">
            <input
              type="checkbox"
              checked={checked}
              onChange={(event) => setChecked(event.target.checked)}
              className="mt-0.5 h-4 w-4 accent-accent"
            />
            <span>{t("paper.gate.acknowledge")}</span>
          </label>
          <Button fullWidth variant="secondary" disabled={!checked || busy} onClick={onAccept}>
            {busy ? t("paper.working") : t("paper.gate.accept")}
          </Button>
        </div>
      )}

      {eligibility.eligible && (
        <Banner tone="info" title={t("paper.gate.eligible")}>
          {t("paper.gate.eligibleBody")}
        </Banner>
      )}

      {error && (
        <Banner tone="negative" title={t("paper.gate.error")}>
          {t("paper.actionErrorBody")}
        </Banner>
      )}
    </Card>
  );
}
