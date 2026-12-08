/** Ask for a period when no previous backtest exists. */

import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { TextField } from "../../design/primitives/TextField";
import { useFocusTrap } from "../../design/useFocusTrap";

interface ComparePeriodDialogProps {
  busy: boolean;
  onCancel: () => void;
  onSubmit: (start: string, end: string) => void;
}

function isoDay(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function defaultRange(): { start: string; end: string } {
  const end = new Date();
  const start = new Date(end);
  start.setUTCMonth(start.getUTCMonth() - 3);
  return { start: isoDay(start), end: isoDay(end) };
}

export function ComparePeriodDialog({ busy, onCancel, onSubmit }: ComparePeriodDialogProps) {
  const { t } = useTranslation();
  const dialogRef = useRef<HTMLDivElement>(null);
  const [range, setRange] = useState(defaultRange);
  const [invalid, setInvalid] = useState(false);

  useFocusTrap(true, dialogRef, busy ? undefined : onCancel);

  const submit = () => {
    if (!range.start || !range.end || range.start >= range.end) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    onSubmit(`${range.start}T00:00:00Z`, `${range.end}T00:00:00Z`);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-4"
      role="presentation"
      onClick={() => {
        if (!busy) {
          onCancel();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="compare-period-title"
        tabIndex={-1}
        className="w-full max-w-[430px] rounded-card border border-line bg-surface-1 p-5 shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="compare-period-title" className="text-headline font-semibold text-ink-1">
          {t("versioning.periodTitle")}
        </h2>
        <p className="mt-1 text-body text-ink-2">{t("versioning.periodBody")}</p>
        <div className="mt-4 space-y-3">
          <TextField
            label={t("versioning.periodStart")}
            type="date"
            value={range.start}
            onChange={(value) => setRange((current) => ({ ...current, start: value }))}
            disabled={busy}
          />
          <TextField
            label={t("versioning.periodEnd")}
            type="date"
            value={range.end}
            onChange={(value) => setRange((current) => ({ ...current, end: value }))}
            disabled={busy}
          />
        </div>
        {invalid && (
          <div className="mt-3">
            <Banner tone="negative" title={t("versioning.periodInvalid")}>
              {t("versioning.periodInvalidBody")}
            </Banner>
          </div>
        )}
        <Button className="mt-4" fullWidth disabled={busy} onClick={submit}>
          {busy ? t("versioning.working") : t("versioning.periodAction")}
        </Button>
        <Button className="mt-2" fullWidth variant="ghost" disabled={busy} onClick={onCancel}>
          {t("versioning.cancel")}
        </Button>
      </div>
    </div>
  );
}
