/** Confirmation sheet for disconnecting an account and wiping credentials. */

import { useEffect } from "react";
import { useTranslation } from "react-i18next";

import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import type { AccountRecord } from "./types";

interface DeleteSheetProps {
  open: boolean;
  account: AccountRecord;
  busy: boolean;
  error: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

export function DeleteSheet({ open, account, busy, error, onCancel, onConfirm }: DeleteSheetProps) {
  const { t } = useTranslation();

  useEffect(() => {
    if (!open) {
      return;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) {
        onCancel();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onCancel, open]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4"
      role="presentation"
      onClick={() => {
        if (!busy) {
          onCancel();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-account-title"
        className="w-full max-w-[430px] rounded-card border border-line bg-surface-1 p-5 shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="delete-account-title" className="text-headline font-semibold text-ink-1">
          {t("accounts.deleteTitle")}
        </h2>
        <p className="mt-2 text-body text-ink-2">{t("accounts.deleteBody")}</p>
        <p className="mt-3 text-body font-semibold text-ink-1" dir="ltr">
          {account.login_masked}
        </p>
        <Banner tone="negative" title={t("accounts.deleteWarning")} className="mt-4">
          {t("accounts.deleteWarningBody")}
        </Banner>
        {error && (
          <Banner tone="negative" title={t("accounts.deleteErrorTitle")} className="mt-3">
            {t("accounts.deleteErrorBody")}
          </Banner>
        )}
        <Button className="mt-4" fullWidth variant="danger" disabled={busy} onClick={onConfirm}>
          {busy ? t("accounts.deleting") : t("accounts.disconnect")}
        </Button>
        <Button className="mt-2" fullWidth variant="ghost" disabled={busy} onClick={onCancel}>
          {t("accounts.cancel")}
        </Button>
      </div>
    </div>
  );
}
