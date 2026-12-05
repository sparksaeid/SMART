import { motion } from "framer-motion";
import type { ReactNode } from "react";

import { cx } from "../lib/cx";
import { fadeUp, useReducedMotionPreference } from "./motion";
import { Button } from "./primitives/Button";

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  actionLabel,
  onAction,
  className,
}: EmptyStateProps) {
  const reduced = useReducedMotionPreference();

  return (
    <motion.div
      initial={reduced ? false : "hidden"}
      animate="visible"
      variants={fadeUp}
      className={cx("flex flex-col items-center justify-center px-4 py-10 text-center", className)}
    >
      {icon && <div className="mb-4 text-ink-3 [&>svg]:h-24 [&>svg]:w-24">{icon}</div>}
      <h3 className="text-headline text-ink-1">{title}</h3>
      {description && <p className="mt-2 max-w-sm text-body text-ink-2">{description}</p>}
      {actionLabel && onAction && (
        <Button className="mt-5" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </motion.div>
  );
}
