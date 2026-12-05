import type { ReactNode } from "react";

import { cx } from "../../lib/cx";

export interface ListRowProps {
  title: ReactNode;
  subtitle?: ReactNode;
  leading?: ReactNode;
  trailing?: ReactNode;
  onClick?: () => void;
  className?: string;
}

export function ListRow({ title, subtitle, leading, trailing, onClick, className }: ListRowProps) {
  const content = (
    <>
      {leading && <span className="flex shrink-0 items-center justify-center">{leading}</span>}
      <span className="min-w-0 flex-1 text-start">
        <span className="block truncate text-body font-semibold text-ink-1">{title}</span>
        {subtitle && (
          <span className="mt-0.5 block truncate text-caption text-ink-3">{subtitle}</span>
        )}
      </span>
      {trailing && <span className="shrink-0">{trailing}</span>}
    </>
  );

  const classes = cx(
    "flex min-h-14 w-full items-center gap-3 border-b border-line py-3 text-start last:border-b-0",
    onClick && "cursor-pointer transition-colors duration-200 hover:bg-surface-2",
    className,
  );

  if (onClick) {
    return (
      <button type="button" className={classes} onClick={onClick}>
        {content}
      </button>
    );
  }
  return <div className={classes}>{content}</div>;
}
