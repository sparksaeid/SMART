/** Position detail: price chart with entry/current, SL/TP and timeline. */

import { useTranslation } from "react-i18next";

import { useReducedMotionPreference } from "../../design/motion";
import { Badge } from "../../design/primitives/Badge";
import { Card } from "../../design/primitives/Card";
import { formatDateTime, formatNumber } from "../../lib/format";
import type { CandlePoint, PositionUpdate } from "./types";

const WIDTH = 600;
const HEIGHT = 220;
const PAD = 14;

interface PositionDetailProps {
  position: PositionUpdate;
  candles: CandlePoint[];
}

interface ParsedCandle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
}

function number(value: string): number | null {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export function PositionDetail({ position, candles }: PositionDetailProps) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const reducedMotion = useReducedMotionPreference();
  const parsed = candles
    .map((candle) => ({
      time: Date.parse(candle.time),
      open: number(candle.open),
      high: number(candle.high),
      low: number(candle.low),
      close: number(candle.close),
    }))
    .filter(
      (candle): candle is ParsedCandle =>
        Number.isFinite(candle.time) &&
        candle.open !== null &&
        candle.high !== null &&
        candle.low !== null &&
        candle.close !== null,
    );

  const entry = number(position.open_price) ?? 0;
  const current = number(position.current_price) ?? entry;
  const stopLoss = position.stop_loss === null ? null : number(position.stop_loss);
  const takeProfit = position.take_profit === null ? null : number(position.take_profit);
  const prices = [
    ...parsed.flatMap((candle) => [candle.high, candle.low]),
    entry,
    current,
    ...(stopLoss === null ? [] : [stopLoss]),
    ...(takeProfit === null ? [] : [takeProfit]),
  ];
  const minimum = Math.min(...prices);
  const maximum = Math.max(...prices);
  const span = maximum - minimum || Math.max(0.0001, Math.abs(maximum) * 0.001);
  const x = (index: number) =>
    parsed.length <= 1 ? WIDTH / 2 : PAD + (index / (parsed.length - 1)) * (WIDTH - PAD * 2);
  const y = (price: number) => PAD + (1 - (price - minimum) / span) * (HEIGHT - PAD * 2);
  const xForTime = (value: string): number => {
    const target = Date.parse(value);
    if (Number.isNaN(target) || parsed.length === 0) {
      return WIDTH - PAD;
    }
    let nearest = 0;
    let distance = Number.POSITIVE_INFINITY;
    parsed.forEach((candle, index) => {
      const next = Math.abs(candle.time - target);
      if (next < distance) {
        distance = next;
        nearest = index;
      }
    });
    return x(nearest);
  };
  const price = (value: number, source: string) => {
    const digits = Math.min(5, Math.max(2, source.split(".")[1]?.length ?? 0));
    return new Intl.NumberFormat(language === "fa" ? "fa-IR" : "en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    }).format(value);
  };
  const opened = new Date(position.opened_at);
  const lastTime = parsed.length > 0 ? parsed[parsed.length - 1].time : opened.getTime();
  const minutes = Math.max(0, Math.floor((lastTime - opened.getTime()) / 60_000));
  const duration =
    minutes < 60
      ? t("positions.durationMinutes", { value: minutes })
      : t("positions.durationHours", {
          hours: Math.floor(minutes / 60),
          minutes: minutes % 60,
        });

  return (
    <Card className="space-y-4 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-caption text-ink-3">{t("positions.side")}</p>
          <h2 className="text-title-2 font-semibold text-ink-1" dir="ltr">
            {position.symbol}
          </h2>
        </div>
        <Badge tone={position.side === "buy" ? "positive" : "negative"}>
          {t(`positions.${position.side}`)}
        </Badge>
      </div>

      <dl className="grid grid-cols-3 gap-2 rounded-card bg-surface-2 p-3">
        <Metric label={t("positions.volume")} value={position.volume} />
        <Metric label={t("positions.entry")} value={price(entry, position.open_price)} />
        <Metric label={t("positions.current")} value={price(current, position.current_price)} />
      </dl>

      {parsed.length === 0 ? (
        <p className="py-8 text-center text-caption text-ink-3">{t("positions.emptyChart")}</p>
      ) : (
        <div
          data-testid="position-chart"
          data-reduced-motion={reducedMotion ? "true" : "false"}
          dir="ltr"
        >
          <svg
            role="img"
            aria-label={t("positions.chartLabel", { symbol: position.symbol })}
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            preserveAspectRatio="none"
            className="h-56 w-full"
          >
            {stopLoss !== null && (
              <line
                data-testid="sl-line"
                x1={PAD}
                x2={WIDTH - PAD}
                y1={y(stopLoss)}
                y2={y(stopLoss)}
                className="stroke-negative"
                strokeWidth={1}
                strokeDasharray="4 4"
              />
            )}
            {takeProfit !== null && (
              <line
                data-testid="tp-line"
                x1={PAD}
                x2={WIDTH - PAD}
                y1={y(takeProfit)}
                y2={y(takeProfit)}
                className="stroke-positive"
                strokeWidth={1}
                strokeDasharray="4 4"
              />
            )}
            {parsed.map((candle, index) => {
              const positive = candle.close >= candle.open;
              const bodyTop = y(Math.max(candle.open, candle.close));
              const bodyBottom = y(Math.min(candle.open, candle.close));
              return (
                <g key={`candle-${index}`}>
                  <line
                    x1={x(index)}
                    x2={x(index)}
                    y1={y(candle.high)}
                    y2={y(candle.low)}
                    className={positive ? "stroke-positive" : "stroke-negative"}
                    strokeWidth={1}
                  />
                  <rect
                    x={x(index) - 2}
                    y={bodyTop}
                    width={4}
                    height={Math.max(1, bodyBottom - bodyTop)}
                    className={positive ? "fill-positive" : "fill-negative"}
                  />
                </g>
              );
            })}
            <line
              data-testid="entry-line"
              x1={PAD}
              x2={WIDTH - PAD}
              y1={y(entry)}
              y2={y(entry)}
              className="stroke-ink-2"
              strokeWidth={1}
              strokeDasharray="6 4"
            />
            <g data-testid="entry-marker">
              <title>{`${t("positions.entry")} ${price(entry, position.open_price)}`}</title>
              <polygon
                points={`${xForTime(position.opened_at)},${y(entry) - 8} ${
                  xForTime(position.opened_at) - 5
                },${y(entry) + 3} ${xForTime(position.opened_at) + 5},${y(entry) + 3}`}
                className="fill-accent"
              />
            </g>
            <g data-testid="current-marker">
              <title>{`${t("positions.current")} ${price(current, position.current_price)}`}</title>
              <circle cx={x(parsed.length - 1)} cy={y(current)} r={4} className="fill-ink-1" />
            </g>
          </svg>
          <div className="flex justify-between text-caption text-ink-3">
            <span>{formatDateTime(opened, language)}</span>
            <span>{formatDateTime(new Date(parsed[parsed.length - 1].time), language)}</span>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2">
        <Legend
          label={t("positions.entry")}
          value={price(entry, position.open_price)}
          tone="text-ink-1"
        />
        <Legend
          label={t("positions.current")}
          value={price(current, position.current_price)}
          tone="text-ink-1"
        />
        <Legend
          label={t("positions.stopLoss")}
          value={stopLoss === null ? "—" : price(stopLoss, position.stop_loss ?? "")}
          tone="text-negative"
        />
        <Legend
          label={t("positions.takeProfit")}
          value={takeProfit === null ? "—" : price(takeProfit, position.take_profit ?? "")}
          tone="text-positive"
        />
      </div>

      <div className="flex items-center justify-between border-t border-line pt-3 text-caption text-ink-3">
        <span>{t("positions.opened", { value: formatDateTime(opened, language) })}</span>
        <span>{duration}</span>
      </div>
      <div className="flex items-center justify-between">
        <span className="text-caption text-ink-3">{t("positions.floatingPnl")}</span>
        <span
          dir="ltr"
          className={
            Number(position.floating_pnl) >= 0
              ? "text-body font-semibold text-positive"
              : "text-body font-semibold text-negative"
          }
        >
          {formatNumber(Number(position.floating_pnl), language)}
        </span>
      </div>
    </Card>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-caption text-ink-3">{label}</dt>
      <dd className="text-body font-medium text-ink-1" dir="ltr">
        {value}
      </dd>
    </div>
  );
}

function Legend({ label, value, tone }: { label: string; value: string; tone: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-caption text-ink-3">{label}</span>
      <span className={`text-body font-medium ${tone}`} dir="ltr">
        {value}
      </span>
    </div>
  );
}
