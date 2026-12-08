import type { ButtonHTMLAttributes, ReactNode } from "react";

import { cx } from "../../lib/cx";

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
type ButtonSize = "sm" | "md" | "lg";

const VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-accent-strong text-white hover:brightness-105",
  secondary: "border border-line bg-surface-2 text-ink-1 hover:bg-surface-3",
  ghost: "bg-transparent text-ink-2 hover:bg-surface-2 hover:text-ink-1",
  danger: "bg-negative-strong text-white hover:brightness-105",
};

const SIZES: Record<ButtonSize, string> = {
  sm: "min-h-11 px-3 text-caption",
  md: "min-h-11 px-4 text-body",
  lg: "min-h-12 px-5 text-headline",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  leadingIcon?: ReactNode;
  trailingIcon?: ReactNode;
  fullWidth?: boolean;
}

export function Button({
  variant = "primary",
  size = "md",
  leadingIcon,
  trailingIcon,
  fullWidth = false,
  className,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type="button"
      className={cx(
        "inline-flex cursor-pointer select-none items-center justify-center gap-2 rounded-button font-semibold transition duration-200 ease-out active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-50",
        VARIANTS[variant],
        SIZES[size],
        fullWidth && "w-full",
        className,
      )}
      {...props}
    >
      {leadingIcon}
      <span>{children}</span>
      {trailingIcon}
    </button>
  );
}
