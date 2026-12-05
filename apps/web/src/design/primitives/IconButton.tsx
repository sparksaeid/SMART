import type { ButtonHTMLAttributes, ReactNode } from "react";

import { cx } from "../../lib/cx";

type IconButtonVariant = "ghost" | "secondary";

export interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  variant?: IconButtonVariant;
  children: ReactNode;
}

export function IconButton({
  label,
  variant = "ghost",
  className,
  children,
  ...props
}: IconButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      className={cx(
        "inline-flex h-11 w-11 cursor-pointer items-center justify-center rounded-button transition duration-200 ease-out active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-50",
        variant === "ghost"
          ? "text-ink-2 hover:bg-surface-2 hover:text-ink-1"
          : "border border-line bg-surface-2 text-ink-1 hover:bg-surface-3",
        className,
      )}
      {...props}
    >
      {children}
    </button>
  );
}
