/** Close-price chart with entry/exit markers from the trade list. */

import { useId } from "react";
import { useTranslation } from "react-i18next";

import { formatDate } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import { toNumber } from "./metrics";
import type { CandleDto, TradeDto } from "./types";

const WIDTH = 600;
const HEIGHT = 220;
const PAD = 12;

interface PriceChartProps {
  candles: CandleDto[];
  trades: TradeDto[];
  label: string;
  emptyLabel: string;
  language: Language;
}

interface ParsedCandle {
  time: number;
  high: number;
  low: number;
  close: number;
}

export function PriceChart({ candles, trades, label, emptyLabel, language }: PriceChartProps) {
  const { t } = useTranslation();
  const clipId = `price${useId().replace(/:/g, "")}`;
  const parsed = candles
    .map((candle) => ({
      time: Date.parse(candle.time),
      high: toNumber(candle.high),
      low: toNumber(candle.low),
      close: toNumber(candle.close),
    }))
    .filter(
      (candle): candle is ParsedCandle =>
        Number.isFinite(candle.time) &&
        candle.high !== null &&
        candle.low !== null &&
        candle.close !== null,
    );
  if (parsed.length === 0) {
    return <p className="py-8 text-center text-caption text-ink-3">{emptyLabel}</p>;
  }

  const markers = trades.flatMap((trade) => {
    const entryPrice = toNumber(trade.entry_price);
    const exitPrice = toNumber(trade.exit_price);
    if (entryPrice === null || exitPrice === null) {
      return [];
    }
    return [
      { kind: "entry" as const, side: trade.side, time: trade.entry_time, price: entryPrice },
      { kind: "exit" as const, side: trade.side, time: trade.exit_time, price: exitPrice },
    ];
  });

  const prices = [
    ...parsed.flatMap((candle) => [candle.low, candle.high]),
    ...markers.map((marker) => marker.price),
  ];
  const minimum = Math.min(...prices);
  const maximum = Math.max(...prices);
  const span = maximum - minimum || Math.max(0.0001, Math.abs(maximum) * 0.001);
  const x = (index: number) =>
    parsed.length <= 1 ? WIDTH / 2 : PAD + (index / (parsed.length - 1)) * (WIDTH - PAD * 2);
  const y = (price: number) => PAD + (1 - (price - minimum) / span) * (HEIGHT - PAD * 2);
  const path = parsed
    .map((candle, index) => `${index === 0 ? "M" : "L"}${x(index)},${y(candle.close)}`)
    .join(" ");

  const indexForTime = (value: string) => {
    const target = Date.parse(value);
    if (Number.isNaN(target) || parsed.length === 0) {
      return null;
    }
    let low = 0;
    let high = parsed.length - 1;
    while (low < high) {
      const middle = Math.floor((low + high) / 2);
      if (parsed[middle].time < target) {
        low = middle + 1;
      } else {
        high = middle;
      }
    }
    return low;
  };

  return (
    <div className="space-y-2">
      <svg
        role="img"
        aria-label={label}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        preserveAspectRatio="none"
        className="h-56 w-full"
      >
        <defs>
          <clipPath id={clipId}>
            <rect x={PAD} y={PAD} width={WIDTH - PAD * 2} height={HEIGHT - PAD * 2} />
          </clipPath>
        </defs>
        <g clipPath={`url(#${clipId})`}>
          {parsed.map((candle, index) => (
            <line
              key={`wick-${index}`}
              x1={x(index)}
              x2={x(index)}
              y1={y(candle.high)}
              y2={y(candle.low)}
              className="stroke-line"
              strokeWidth={1}
            />
          ))}
          <path d={path} fill="none" strokeWidth={1.5} className="stroke-accent" />
          {markers.map((marker, index) => {
            const candleIndex = indexForTime(marker.time);
            if (candleIndex === null) {
              return null;
            }
            const cx = x(candleIndex);
            const cy = y(marker.price);
            const buy = marker.side === "buy";
            const sideLabel = buy ? t("backtest.sideBuy") : t("backtest.sideSell");
            const kindLabel =
              marker.kind === "entry" ? t("backtest.markerEntry") : t("backtest.markerExit");
            const description = `${sideLabel} · ${kindLabel} · ${formatDate(
              new Date(marker.time),
              language,
            )}`;
            if (marker.kind === "entry") {
              const points = buy
                ? `${cx},${cy - 7} ${cx - 5},${cy + 3} ${cx + 5},${cy + 3}`
                : `${cx},${cy + 7} ${cx - 5},${cy - 3} ${cx + 5},${cy - 3}`;
              return (
                <g key={`marker-${index}`} data-testid="trade-marker">
                  <title>{description}</title>
                  <polygon points={points} className={buy ? "fill-positive" : "fill-negative"} />
                </g>
              );
            }
            return (
              <g key={`marker-${index}`} data-testid="trade-marker">
                <title>{description}</title>
                <circle
                  cx={cx}
                  cy={cy}
                  r={4}
                  strokeWidth={1.5}
                  className="fill-surface-1 stroke-ink-1"
                />
              </g>
            );
          })}
        </g>
      </svg>
      <div className="flex justify-between text-caption text-ink-3">
        <span>{formatDate(new Date(parsed[0].time), language)}</span>
        <span>{formatDate(new Date(parsed[parsed.length - 1].time), language)}</span>
      </div>
    </div>
  );
}
