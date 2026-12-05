import type { HTMLAttributes } from "react";

import { cx } from "../lib/cx";
import { useReducedMotionPreference } from "./motion";

type SkeletonVariant = "line" | "block" | "circle";

const VARIANTS: Record<SkeletonVariant, string> = {
  line: "h-4 w-full rounded-full",
  block: "h-24 w-full rounded-card",
  circle: "h-12 w-12 rounded-full",
};

export interface SkeletonProps extends HTMLAttributes<HTMLDivElement> {
  variant?: SkeletonVariant;
}

export function Skeleton({ variant = "line", className, ...props }: SkeletonProps) {
  const reduced = useReducedMotionPreference();

  return (
    <div
      aria-hidden="true"
      data-reduced-motion={reduced ? "true" : "false"}
      className={cx("bg-surface-3", !reduced && "animate-pulse", VARIANTS[variant], className)}
      {...props}
    />
  );
}
