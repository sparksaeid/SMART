/** Tokenized equity chart with a drawdown underlay and a pointer crosshair. */

import { motion } from "framer-motion";
import { useId, useMemo, useState } from "react";

import { formatDate, formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import { useReducedMotionPreference } from "../../../design/motion";

const WIDTH = 600;
const HEIGHT = 220;
const PAD_X = 8;
const EQUITY_TOP = 12;
const EQUITY_BOTTOM = 150;
const DD_TOP = 166;
const DD_BOTTOM = 208;

export interface EquityChartPoint {
  time: string;
  equity: number;
}

export interface EquityChartProps {
  points: EquityChartPoint[];
  label: string;
  emptyLabel: string;
  language: Language;
}

interface Geometry {
  equityPath: string;
  equityArea: string;
  drawdownPath: string;
  drawdownArea: string;
  xs: number[];
  ys: number[];
  drawdowns: number[];
}

function geometry(points: EquityChartPoint[]): Geometry {
  const values = points.map((point) => point.equity);
  const minimum = Math.min(...values);
  const maximum = Math.max(...values);
  const span = maximum - minimum || Math.max(1, Math.abs(maximum) * 0.01);
  const x = (index: number) =>
    points.length <= 1 ? WIDTH / 2 : PAD_X + (index / (points.length - 1)) * (WIDTH - PAD_X * 2);
  const y = (value: number) =>
    EQUITY_TOP + (1 - (value - minimum) / span) * (EQUITY_BOTTOM - EQUITY_TOP);
  const xs = points.map((_, index) => x(index));
  const ys = values.map(y);
  let peak = values[0] ?? 0;
  const drawdowns = values.map((value) => {
    peak = Math.max(peak, value);
    const drawdown = peak > 0 ? (value / peak - 1) * 100 : 0;
    return drawdown;
  });
  const maxDrawdown = Math.max(...drawdowns.map(Math.abs), 0.0001);
  const ddY = (value: number) => DD_BOTTOM - (Math.abs(value) / maxDrawdown) * (DD_BOTTOM - DD_TOP);
  const equityPath = xs
    .map((cx, index) => `${index === 0 ? "M" : "L"}${cx},${ys[index]}`)
    .join(" ");
  const equityArea = `${equityPath} L${xs.at(-1)},${EQUITY_BOTTOM} L${xs[0]},${EQUITY_BOTTOM} Z`;
  const drawdownPath = xs
    .map((cx, index) => `${index === 0 ? "M" : "L"}${cx},${ddY(drawdowns[index] ?? 0)}`)
    .join(" ");
  const drawdownArea = `${drawdownPath} L${xs.at(-1)},${DD_BOTTOM} L${xs[0]},${DD_BOTTOM} Z`;
  return { equityPath, equityArea, drawdownPath, drawdownArea, xs, ys, drawdowns };
}

export function EquityChart({ points, label, emptyLabel, language }: EquityChartProps) {
  const reduced = useReducedMotionPreference();
  const gradientId = `eq${useId().replace(/:/g, "")}`;
  const hatchId = `dd${useId().replace(/:/g, "")}`;
  const [active, setActive] = useState<number | null>(null);
  const data = useMemo(() => geometry(points), [points]);

  if (points.length === 0) {
    return <p className="py-8 text-center text-caption text-ink-3">{emptyLabel}</p>;
  }

  const activePoint = active === null ? null : points[active];
  const activeX = active === null ? null : data.xs[active];
  const activeY = active === null ? null : data.ys[active];
  const activeDrawdown = active === null ? null : data.drawdowns[active];

  return (
    <div className="space-y-2">
      <div
        role="img"
        aria-label={label}
        className="relative touch-pan-y"
        onPointerMove={(event) => {
          const rect = event.currentTarget.getBoundingClientRect();
          const ratio = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
          setActive(Math.round(ratio * (points.length - 1)));
        }}
        onPointerLeave={() => setActive(null)}
      >
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="h-56 w-full" preserveAspectRatio="none">
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--color-accent)" stopOpacity="0.25" />
              <stop offset="100%" stopColor="var(--color-accent)" stopOpacity="0" />
            </linearGradient>
            <pattern id={hatchId} patternUnits="userSpaceOnUse" width="6" height="6">
              <path d="M0 6 L6 0" stroke="var(--color-negative)" strokeWidth="1" opacity="0.35" />
            </pattern>
          </defs>
          <motion.path
            d={data.equityArea}
            fill={`url(#${gradientId})`}
            initial={reduced ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: reduced ? 0 : 0.4 }}
          />
          <motion.path
            d={data.equityPath}
            fill="none"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="stroke-accent"
            initial={reduced ? false : { pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: reduced ? 0 : 0.6, ease: [0.2, 0.8, 0.2, 1] }}
          />
          <path d={data.drawdownArea} fill={`url(#${hatchId})`} />
          <path
            d={data.drawdownPath}
            fill="none"
            strokeWidth={1}
            strokeLinejoin="round"
            className="stroke-negative"
            opacity={0.7}
          />
          <line
            x1={PAD_X}
            x2={WIDTH - PAD_X}
            y1={EQUITY_BOTTOM + 8}
            y2={EQUITY_BOTTOM + 8}
            className="stroke-line"
            strokeWidth={1}
          />
          {activeX !== null && activeY !== null && (
            <>
              <line
                x1={activeX}
                x2={activeX}
                y1={EQUITY_TOP}
                y2={DD_BOTTOM}
                className="stroke-ink-3"
                strokeWidth={1}
                strokeDasharray="3 3"
              />
              <circle cx={activeX} cy={activeY} r={4} className="fill-accent" />
            </>
          )}
        </svg>

        <div className="flex justify-between text-caption text-ink-3">
          <span>{formatDate(new Date(points[0].time), language)}</span>
          <span>{formatDate(new Date(points[points.length - 1].time), language)}</span>
        </div>

        {activePoint && activeX !== null && activeDrawdown !== null && (
          <div
            className="pointer-events-none absolute top-2 z-10 min-w-40 rounded-card border border-line bg-surface-1 p-2 shadow-lg"
            style={{
              left: `${Math.min(88, Math.max(12, (activeX / WIDTH) * 100))}%`,
              transform: "translateX(-50%)",
            }}
          >
            <p className="text-caption text-ink-3">
              {formatDate(new Date(activePoint.time), language)}
            </p>
            <p className="text-body font-semibold text-ink-1 tabular-nums" dir="ltr">
              {formatNumber(activePoint.equity, language)} USD
            </p>
            <p className="text-caption text-negative tabular-nums" dir="ltr">
              {formatNumber(activeDrawdown, language)}%
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
