/** Account KPIs and a daily P/L calendar heatmap. */

import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Card } from "../../design/primitives/Card";
import { cx } from "../../lib/cx";
import type { AccountStatsData } from "./types";

interface AccountStatsProps {
  stats: AccountStatsData;
  month?: string;
}

function monthCells(month: string): (string | null)[] {
  const [year, monthNumber] = month.split("-").map(Number);
  const first = new Date(Date.UTC(year, monthNumber - 1, 1));
  const total = new Date(Date.UTC(year, monthNumber, 0)).getUTCDate();
  const offset = (first.getUTCDay() + 6) % 7;
  const days = Array.from({ length: total }, (_, index) =>
    new Date(Date.UTC(year, monthNumber - 1, index + 1)).toISOString().slice(0, 10),
  );
  return [...Array.from({ length: offset }, () => null), ...days];
}

export function AccountStats({ stats, month }: AccountStatsProps) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const locale = language === "fa" ? "fa-IR" : "en-US";
  const [fallbackMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const selectedMonth = month ?? fallbackMonth;
  const byDay = new Map(stats.calendar.map((day) => [day.day, day]));
  const cells = monthCells(selectedMonth);
  const [year, monthNumber] = selectedMonth.split("-").map(Number);
  const first = new Date(Date.UTC(year, monthNumber - 1, 1));
  const monthLabel = new Intl.DateTimeFormat(locale, {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(first);
  const weekdays = Array.from({ length: 7 }, (_, index) =>
    new Intl.DateTimeFormat(locale, { weekday: "short", timeZone: "UTC" }).format(
      new Date(Date.UTC(2024, 0, 1 + index)),
    ),
  );
  const money = (value: string | null) =>
    value === null
      ? "—"
      : new Intl.NumberFormat(locale, {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        }).format(Number(value));
  const ratio = (value: string | null) =>
    value === null
      ? "—"
      : new Intl.NumberFormat(locale, {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        }).format(Number(value));
  const percent = new Intl.NumberFormat(locale, {
    style: "percent",
    maximumFractionDigits: 2,
  }).format(Number(stats.win_rate));

  return (
    <div className="space-y-4">
      <Card className="p-5">
        <h2 className="text-title-2 font-semibold text-ink-1">{t("stats.summary")}</h2>
        <p className="mt-1 text-body text-ink-2">{t("stats.subtitle")}</p>
        <div className="mt-4 grid grid-cols-3 gap-2">
          <Kpi label={t("stats.today")} value={money(stats.pnl_today)} tone={stats.pnl_today} />
          <Kpi label={t("stats.week")} value={money(stats.pnl_week)} tone={stats.pnl_week} />
          <Kpi label={t("stats.month")} value={money(stats.pnl_month)} tone={stats.pnl_month} />
        </div>
      </Card>

      <Card className="p-5">
        <div className="grid grid-cols-2 gap-4">
          <Metric label={t("stats.winRate")} value={percent} />
          <Metric label={t("stats.profitFactor")} value={ratio(stats.profit_factor)} />
          <Metric label={t("stats.avgR")} value={ratio(stats.avg_r)} />
          <Metric label={t("stats.maxDrawdown")} value={money(stats.max_drawdown)} />
          <Metric label={t("stats.bestTrade")} value={money(stats.best_trade)} />
          <Metric label={t("stats.worstTrade")} value={money(stats.worst_trade)} />
        </div>
        <p className="mt-4 border-t border-line pt-3 text-caption text-ink-3">
          {t("stats.tradeCount", {
            total: stats.total_trades,
            wins: stats.wins,
            losses: stats.losses,
            breakeven: stats.breakeven,
          })}
        </p>
      </Card>

      <Card className="p-5">
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-headline font-semibold text-ink-1">{t("stats.calendar")}</h3>
          <span className="text-caption text-ink-3">{monthLabel}</span>
        </div>
        <div className="mt-3 grid grid-cols-7 gap-1 text-center text-caption text-ink-3">
          {weekdays.map((day) => (
            <span key={day}>{day}</span>
          ))}
        </div>
        <div className="mt-1 grid grid-cols-7 gap-1" data-testid="pnl-heatmap">
          {cells.map((day, index) => {
            if (day === null) {
              return <span key={`empty-${index}`} aria-hidden />;
            }
            const entry = byDay.get(day);
            const value = entry ? Number(entry.profit) : 0;
            const tone = !entry
              ? "bg-surface-2"
              : value > 0
                ? "bg-positive-soft"
                : value < 0
                  ? "bg-negative-soft"
                  : "bg-surface-3";
            return (
              <span
                key={day}
                data-testid="heatmap-day"
                aria-label={
                  entry
                    ? t("stats.dayCell", {
                        date: day,
                        profit: money(entry.profit),
                        trades: entry.trades,
                      })
                    : t("stats.noTrades", { date: day })
                }
                title={entry ? `${day}: ${entry.profit}` : day}
                className={cx("aspect-square rounded-sm", tone)}
              />
            );
          })}
        </div>
      </Card>
    </div>
  );
}

function Kpi({ label, value, tone }: { label: string; value: string; tone: string }) {
  const numeric = Number(tone);
  return (
    <div className="rounded-card bg-surface-2 p-3">
      <p className="text-caption text-ink-3">{label}</p>
      <p
        className={cx(
          "mt-1 text-body font-semibold",
          numeric > 0 ? "text-positive" : numeric < 0 ? "text-negative" : "text-ink-1",
        )}
        dir="ltr"
      >
        {value}
      </p>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-caption text-ink-3">{label}</p>
      <p className="mt-1 text-body font-semibold text-ink-1" dir="ltr">
        {value}
      </p>
    </div>
  );
}
