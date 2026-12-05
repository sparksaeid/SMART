import type { HTMLAttributes } from "react";

import { cx } from "../../lib/cx";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  padded?: boolean;
}

export function Card({ padded = true, className, ...props }: CardProps) {
  return (
    <div
      className={cx("rounded-card border border-line bg-surface-1", padded && "p-4", className)}
      {...props}
    />
  );
}
