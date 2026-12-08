/** Update available card with changelog, parameter diff and actions. */

import { ArrowRightLeft, RotateCcw, ShieldAlert, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import type { Language } from "../strategies/types";
import type { ParamChange, UpdateCard as UpdateCardRecord } from "./types";

interface UpdateCardProps {
  update: UpdateCardRecord;
  language: Language;
  busy?: boolean;
  onUpgrade: () => void;
  onBacktestBoth: () => void;
  onRollback?: () => void;
  canRollback?: boolean;
}

export function UpdateCard({
  update,
  language,
  busy = false,
  onUpgrade,
  onBacktestBoth,
  onRollback,
  canRollback = false,
}: UpdateCardProps) {
  const { t } = useTranslation();
  const latest = update.latest_version;

  return (
    <Card className="space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-soft text-accent">
            <Sparkles size={18} aria-hidden />
          </span>
          <div>
            <h2 className="text-headline text-ink-1">{t("versioning.title")}</h2>
            <p className="text-caption text-ink-3">
              {latest
                ? t("versioning.currentTo", {
                    current: update.current_version,
                    latest,
                  })
                : t("versioning.upToDate", { current: update.current_version })}
            </p>
          </div>
        </div>
        <Badge tone={update.breaking ? "negative" : update.available ? "positive" : "neutral"}>
          {update.breaking
            ? t("versioning.breaking")
            : update.available
              ? t("versioning.available")
              : t("versioning.none")}
        </Badge>
      </div>

      {latest && (
        <>
          <p className="whitespace-pre-line text-body text-ink-2">
            {language === "fa" ? update.changelog_fa : update.changelog_en}
          </p>
          {update.changes.length > 0 && (
            <div className="space-y-1.5 rounded-card bg-surface-2 p-3">
              {update.changes.map((change) => (
                <Change key={change.key} change={change} />
              ))}
            </div>
          )}
          {update.breaking && (
            <Banner tone="warning" title={t("versioning.breakingTitle")}>
              {t("versioning.breakingBody")}
            </Banner>
          )}
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              leadingIcon={<ArrowRightLeft size={16} aria-hidden />}
              disabled={busy}
              onClick={onBacktestBoth}
            >
              {t("versioning.backtestBoth")}
            </Button>
            <Button
              leadingIcon={<Sparkles size={16} aria-hidden />}
              disabled={busy || !update.available}
              onClick={onUpgrade}
            >
              {t("versioning.upgrade", { version: latest })}
            </Button>
          </div>
        </>
      )}

      {canRollback && onRollback && (
        <Button
          variant="ghost"
          leadingIcon={<RotateCcw size={16} aria-hidden />}
          disabled={busy}
          onClick={onRollback}
        >
          {t("versioning.rollback")}
        </Button>
      )}
    </Card>
  );
}

function Change({ change }: { change: ParamChange }) {
  const { t } = useTranslation();
  const tone =
    change.kind === "added" ? "positive" : change.kind === "removed" ? "negative" : "warning";
  return (
    <div className="flex flex-wrap items-center gap-2 text-caption">
      <Badge tone={tone}>{t(`versioning.kinds.${change.kind}`)}</Badge>
      <span className="font-semibold text-ink-1" dir="ltr">
        {change.key}
      </span>
      {change.old_key && change.old_key !== change.key && (
        <span className="text-ink-3" dir="ltr">
          ({change.old_key})
        </span>
      )}
      <span className="text-ink-3" dir="ltr">
        {format(change.old)} → {format(change.new)}
      </span>
      {change.kind === "added" && <ShieldAlert size={12} className="text-positive" aria-hidden />}
    </div>
  );
}

function format(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}
