import { useId } from "react";

import { cx } from "../../lib/cx";

export interface SwitchProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  description?: string;
  disabled?: boolean;
  className?: string;
}

export function Switch({
  checked,
  onChange,
  label,
  description,
  disabled = false,
  className,
}: SwitchProps) {
  const labelId = useId();
  const descriptionId = useId();

  return (
    <div className={cx("flex min-h-14 items-center justify-between gap-4", className)}>
      <div className="min-w-0">
        <span id={labelId} className="block text-body font-medium text-ink-1">
          {label}
        </span>
        {description && (
          <span id={descriptionId} className="mt-0.5 block text-caption text-ink-3">
            {description}
          </span>
        )}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={labelId}
        aria-describedby={description ? descriptionId : undefined}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className="inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span
          className={cx(
            "flex h-6 w-11 items-center rounded-full p-0.5 transition-colors duration-200",
            checked ? "justify-end bg-accent-strong" : "justify-start bg-surface-3",
          )}
        >
          <span className="h-5 w-5 rounded-full bg-white shadow-sm" />
        </span>
      </button>
    </div>
  );
}
