import { AlertTriangle, CloudOff, Inbox, ShieldOff, Wrench } from "lucide-react";
import { motion } from "framer-motion";

import { cx } from "../lib/cx";
import { EmptyState } from "./EmptyState";
import { fadeUp, useReducedMotionPreference } from "./motion";
import { Button } from "./primitives/Button";
import { Skeleton } from "./Skeleton";

export type ViewState = "loading" | "empty" | "error" | "offline" | "maintenance" | "forbidden";

const ICONS = {
  error: AlertTriangle,
  offline: CloudOff,
  maintenance: Wrench,
  forbidden: ShieldOff,
} as const;

export interface StateViewProps {
  state: ViewState;
  title: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
}

export function StateView({
  state,
  title,
  description,
  actionLabel,
  onAction,
  className,
}: StateViewProps) {
  const reduced = useReducedMotionPreference();

  if (state === "loading") {
    return (
      <div
        role="status"
        aria-busy="true"
        aria-label={title}
        className={cx("space-y-3 p-4", className)}
      >
        <Skeleton className="h-5 w-32" />
        <Skeleton variant="block" />
        <Skeleton className="h-4 w-2/3" />
      </div>
    );
  }

  if (state === "empty") {
    return (
      <EmptyState
        icon={<Inbox strokeWidth={1.25} aria-hidden />}
        title={title}
        description={description}
        actionLabel={actionLabel}
        onAction={onAction}
        className={className}
      />
    );
  }

  const Icon = ICONS[state];

  return (
    <motion.div
      role={state === "error" ? "alert" : "status"}
      initial={reduced ? false : "hidden"}
      animate="visible"
      variants={fadeUp}
      className={cx("flex flex-col items-center px-4 py-8 text-center", className)}
    >
      <Icon className="h-16 w-16 text-ink-3" strokeWidth={1.25} aria-hidden />
      <h3 className="mt-3 text-headline text-ink-1">{title}</h3>
      {description && <p className="mt-2 max-w-sm text-body text-ink-2">{description}</p>}
      {actionLabel && onAction && (
        <Button className="mt-5" variant="secondary" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </motion.div>
  );
}
