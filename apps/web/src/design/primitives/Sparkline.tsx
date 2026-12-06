import { useId } from "react";

import { cx } from "../../lib/cx";

export interface SparklineProps {
  values: number[];
  label: string;
  width?: number;
  height?: number;
  className?: string;
}

export function Sparkline({ values, label, width = 280, height = 64, className }: SparklineProps) {
  const gradientId = `spark${useId().replace(/:/g, "")}`;
  const finite = values.filter((value) => Number.isFinite(value));
  const minimum = finite.length > 0 ? Math.min(...finite) : 0;
  const maximum = finite.length > 0 ? Math.max(...finite) : 1;
  const span = maximum - minimum || 1;
  const flat = maximum === minimum;
  const point = (value: number, index: number) => {
    const x = finite.length <= 1 ? width / 2 : (index / (finite.length - 1)) * width;
    const y = flat ? height / 2 : height - 4 - ((value - minimum) / span) * (height - 8);
    return `${x.toFixed(2)},${y.toFixed(2)}`;
  };
  const line =
    finite.length > 0 ? finite.map(point).join(" ") : `0,${height / 2} ${width},${height / 2}`;

  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      className={cx("h-16 w-full", className)}
    >
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.28" />
          <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={`0,${height} ${line} ${width},${height}`} fill={`url(#${gradientId})`} />
      <polyline
        points={line}
        fill="none"
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="stroke-accent"
      />
    </svg>
  );
}
