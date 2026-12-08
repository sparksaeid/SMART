import type { ButtonHTMLAttributes } from "react";

import { cx } from "../../lib/cx";

export interface ChipProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  selected?: boolean;
}

export function Chip({ selected = false, className, ...props }: ChipProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={cx(
        "inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-full border px-3 text-caption font-medium transition duration-200",
        selected
          ? "border-accent bg-accent-soft text-accent"
          : "border-line bg-surface-2 text-ink-2 hover:text-ink-1",
        className,
      )}
      {...props}
    />
  );
}
