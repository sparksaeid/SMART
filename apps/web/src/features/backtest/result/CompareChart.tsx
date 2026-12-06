/** Two normalized equity curves overlaid for comparison. */

import type { EquityPointDto } from "./types";

const WIDTH = 600;
const HEIGHT = 220;
const PAD = 12;

export interface CompareSeries {
  label: string;
  points: EquityPointDto[];
}

interface CompareChartProps {
  series: [CompareSeries, CompareSeries];
  label: string;
  emptyLabel: string;
}

export function CompareChart({ series, label, emptyLabel }: CompareChartProps) {
  const curves = series.map((item) => {
    const values = item.points
      .map((point) => Number(point.equity))
      .filter((value) => Number.isFinite(value));
    const first = values[0];
    return {
      label: item.label,
      values:
        first === undefined || first === 0 ? [] : values.map((value) => (value / first - 1) * 100),
    };
  });
  const all = curves.flatMap((curve) => curve.values);
  if (all.length === 0) {
    return <p className="py-8 text-center text-caption text-ink-3">{emptyLabel}</p>;
  }
  const minimum = Math.min(...all, 0);
  const maximum = Math.max(...all, 0);
  const span = maximum - minimum || 1;
  const x = (index: number, length: number) =>
    length <= 1 ? WIDTH / 2 : PAD + (index / (length - 1)) * (WIDTH - PAD * 2);
  const y = (value: number) => PAD + (1 - (value - minimum) / span) * (HEIGHT - PAD * 2);
  const paths = curves.map((curve) =>
    curve.values
      .map(
        (value, index) => `${index === 0 ? "M" : "L"}${x(index, curve.values.length)},${y(value)}`,
      )
      .join(" "),
  );

  return (
    <div className="space-y-2">
      <svg
        role="img"
        aria-label={label}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        preserveAspectRatio="none"
        className="h-56 w-full"
      >
        <line
          x1={PAD}
          x2={WIDTH - PAD}
          y1={y(0)}
          y2={y(0)}
          className="stroke-line"
          strokeDasharray="3 3"
        />
        {paths.map((path, index) => (
          <path
            key={`curve-${index}`}
            d={path}
            fill="none"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
            className={index === 0 ? "stroke-accent" : "stroke-info"}
          />
        ))}
      </svg>
      <div className="flex flex-wrap gap-4 text-caption text-ink-3">
        {curves.map((curve, index) => (
          <span key={`legend-${index}`} className="inline-flex items-center gap-2">
            <span
              className={`h-0.5 w-5 rounded-full ${index === 0 ? "bg-accent" : "bg-info"}`}
              aria-hidden
            />
            {curve.label}
          </span>
        ))}
      </div>
    </div>
  );
}
