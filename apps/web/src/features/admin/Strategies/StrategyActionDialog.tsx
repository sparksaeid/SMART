/** Confirmation and editor dialogs for admin strategy actions. */

import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { useFocusTrap } from "../../../design/useFocusTrap";
import type { StrategyAction } from "./types";

interface StrategyActionDialogProps {
  action: StrategyAction;
  busy: boolean;
  onCancel: () => void;
  onSubmit: (payload?: Record<string, string>) => void;
}

const TEXTAREA =
  "min-h-24 w-full rounded-input border border-line bg-surface-2 px-3 py-2 text-body text-ink-1 outline-none transition-colors placeholder:text-ink-3 hover:bg-surface-3 focus:border-accent focus:bg-surface-1";

export function StrategyActionDialog({
  action,
  busy,
  onCancel,
  onSubmit,
}: StrategyActionDialogProps) {
  const { t } = useTranslation();
  const dialogRef = useRef<HTMLDivElement>(null);
  const [english, setEnglish] = useState(
    action.kind === "changelog" ? action.version.changelog_en : "",
  );
  const [persian, setPersian] = useState(
    action.kind === "changelog" ? action.version.changelog_fa : "",
  );
  const [invalid, setInvalid] = useState(false);
  const needsText = action.kind === "deprecate" || action.kind === "changelog";

  useFocusTrap(true, dialogRef, busy ? undefined : onCancel);

  const submit = () => {
    if (needsText && (!english.trim() || !persian.trim())) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    if (action.kind === "deprecate") {
      onSubmit({ message_en: english.trim(), message_fa: persian.trim() });
    } else if (action.kind === "changelog") {
      onSubmit({ changelog_en: english.trim(), changelog_fa: persian.trim() });
    } else {
      onSubmit();
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-4 sm:items-center"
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
        aria-labelledby="admin-strategy-dialog-title"
        tabIndex={-1}
        className="w-full max-w-[520px] rounded-card border border-line bg-surface-1 p-5 shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="admin-strategy-dialog-title" className="text-headline font-semibold text-ink-1">
          {t(`admin.strategies.dialogs.${action.kind}.title`, {
            version: action.version.version,
          })}
        </h2>
        <p className="mt-2 text-body text-ink-2">
          {t(`admin.strategies.dialogs.${action.kind}.body`, {
            version: action.version.version,
          })}
        </p>

        {needsText && (
          <div className="mt-4 space-y-3">
            <label className="block text-body font-medium text-ink-1">
              {t(
                action.kind === "deprecate"
                  ? "admin.strategies.fields.messageEn"
                  : "admin.strategies.fields.changelogEn",
              )}
              <textarea
                className={`${TEXTAREA} mt-2`}
                dir="ltr"
                value={english}
                disabled={busy}
                onChange={(event) => setEnglish(event.target.value)}
              />
            </label>
            <label className="block text-body font-medium text-ink-1">
              {t(
                action.kind === "deprecate"
                  ? "admin.strategies.fields.messageFa"
                  : "admin.strategies.fields.changelogFa",
              )}
              <textarea
                className={`${TEXTAREA} mt-2`}
                dir="rtl"
                value={persian}
                disabled={busy}
                onChange={(event) => setPersian(event.target.value)}
              />
            </label>
          </div>
        )}

        {invalid && (
          <div className="mt-3">
            <Banner tone="negative" title={t("admin.strategies.fields.requiredTitle")}>
              {t("admin.strategies.fields.requiredBody")}
            </Banner>
          </div>
        )}

        <Button className="mt-4" fullWidth disabled={busy} onClick={submit}>
          {busy
            ? t("admin.strategies.working")
            : t(`admin.strategies.dialogs.${action.kind}.action`)}
        </Button>
        <Button className="mt-2" fullWidth variant="ghost" disabled={busy} onClick={onCancel}>
          {t("admin.strategies.cancel")}
        </Button>
      </div>
    </div>
  );
}
