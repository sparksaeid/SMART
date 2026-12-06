import { RotateCcw } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { FieldError } from "./validation";

export interface FieldShellProps {
  id: string;
  label: string;
  description?: string;
  unit?: string;
  dirty: boolean;
  error?: FieldError;
  onReset: () => void;
  children: ReactNode;
}

export function FieldShell({
  id,
  label,
  description,
  unit,
  dirty,
  error,
  onReset,
  children,
}: FieldShellProps) {
  const { t } = useTranslation();
  return (
    <div className="space-y-2 px-4 py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <label id={`${id}-label`} htmlFor={id} className="text-body font-medium text-ink-1">
            {label}
          </label>
          {description && (
            <p id={`${id}-help`} className="mt-0.5 text-caption text-ink-3">
              {description}
            </p>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          {unit && <span className="text-caption text-ink-3">{unit}</span>}
          {dirty && (
            <ResetButton label={t("schemaForm.resetField", { field: label })} onClick={onReset} />
          )}
        </div>
      </div>
      {children}
      <FieldErrorText id={id} error={error} />
    </div>
  );
}

export function ResetButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      className="inline-flex h-11 w-11 cursor-pointer items-center justify-center rounded-full text-ink-3 transition-colors hover:bg-surface-2 hover:text-ink-1"
    >
      <RotateCcw size={15} aria-hidden />
    </button>
  );
}

export function FieldErrorText({ id, error }: { id: string; error?: FieldError }) {
  const { t } = useTranslation();
  if (!error) {
    return null;
  }
  return (
    <p id={`${id}-error`} role="alert" className="text-caption text-negative">
      {t(`schemaForm.errors.${error.code}`, {
        minimum: error.minimum ?? 0,
        maximum: error.maximum ?? 0,
      })}
    </p>
  );
}
