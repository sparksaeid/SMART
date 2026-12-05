import type { ReactNode } from "react";

import { cx } from "../../lib/cx";

type BannerTone = "info" | "warning" | "negative";

const TONES: Record<BannerTone, string> = {
  info: "border-info bg-info-soft text-info",
  warning: "border-warning bg-warning-soft text-warning",
  negative: "border-negative bg-negative-soft text-negative",
};

export interface BannerProps {
  tone?: BannerTone;
  title: string;
  children?: ReactNode;
  className?: string;
}

export function Banner({ tone = "info", title, children, className }: BannerProps) {
  return (
    <div
      role={tone === "negative" ? "alert" : "status"}
      className={cx("rounded-card border p-3", TONES[tone], className)}
    >
      <p className="text-body font-semibold">{title}</p>
      {children && <p className="mt-1 text-caption text-ink-2">{children}</p>}
    </div>
  );
}
