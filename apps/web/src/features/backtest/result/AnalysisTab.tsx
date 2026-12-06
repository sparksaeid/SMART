/** Long/short, weekday, session and R-multiple breakdowns. */

import { useTranslation } from "react-i18next";

import { Badge } from "../../../design/primitives/Badge";
import { Card } from "../../../design/primitives/Card";
import { formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import { money, percent, signedMoney, toNumber } from "./metrics";
import type { BacktestSummaryDto, BreakdownDto } from "./types";

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const SESSIONS = ["asia", "london", "new_york", "late"];
const R_BUCKETS = ["<-2", "-2..-1", "-1..0", "0..1", "1..2", "2..3", ">3"];

interface AnalysisTabProps {
  summary: BacktestSummaryDto;
  language: Language;
}

export function AnalysisTab({ summary, language }: AnalysisTabProps) {
  const { t } = useTranslation();

  if (summary.trade_count === 0) {
    return (
      <Card>
        <p className="text-caption text-ink-3">{t("backtest.analysisEmpty")}</p>
      </Card>
    );
  }

  const weekdayRows = WEEKDAYS.flatMap((day) => {
    const breakdown = summary.weekdays[day];
    return breakdown ? [{ label: t(`backtest.weekdays.${day.toLowerCase()}`), breakdown }] : [];
  });
  const sessionRows = SESSIONS.flatMap((session) => {
    const breakdown = summary.sessions[session];
    return breakdown ? [{ label: t(`backtest.sessions.${session}`), breakdown }] : [];
  });
  const maximumR = Math.max(...R_BUCKETS.map((bucket) => summary.r_distribution[bucket] ?? 0), 1);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <DirectionCard
          label={t("backtest.long")}
          breakdown={summary.long}
          tone="positive"
          language={language}
        />
        <DirectionCard
          label={t("backtest.short")}
          breakdown={summary.short}
          tone="info"
          language={language}
        />
      </div>

      <Card className="space-y-2">
        <h2 className="text-body font-semibold text-ink-1">{t("backtest.weekdaysTitle")}</h2>
        <BreakdownTable rows={weekdayRows} language={language} />
      </Card>

      <Card className="space-y-2">
        <h2 className="text-body font-semibold text-ink-1">{t("backtest.sessionsTitle")}</h2>
        <BreakdownTable rows={sessionRows} language={language} />
      </Card>

      <Card className="space-y-3">
        <h2 className="text-body font-semibold text-ink-1">{t("backtest.rTitle")}</h2>
        <p className="text-caption text-ink-3">{t("backtest.rSubtitle")}</p>
        <div className="space-y-2">
          {R_BUCKETS.map((bucket) => {
            const count = summary.r_distribution[bucket] ?? 0;
            return (
              <div key={bucket} className="grid grid-cols-[3rem_1fr_2rem] items-center gap-2">
                <span className="text-caption text-ink-3 tabular-nums" dir="ltr">
                  {bucket}
                </span>
                <span className="h-2 overflow-hidden rounded-full bg-surface-3">
                  <span
                    className="block h-2 rounded-full bg-accent"
                    style={{ width: `${(count / maximumR) * 100}%` }}
                  />
                </span>
                <span
                  className="text-end text-caption font-semibold text-ink-1 tabular-nums"
                  dir="ltr"
                >
                  {formatNumber(count, language)}
                </span>
              </div>
            );
          })}
          <p className="text-caption text-ink-3">{t("backtest.rEmptyHint")}</p>
        </div>
      </Card>
    </div>
  );
}

function DirectionCard({
  label,
  breakdown,
  tone,
  language,
}: {
  label: string;
  breakdown: BreakdownDto;
  tone: "positive" | "info";
  language: Language;
}) {
  const { t } = useTranslation();
  return (
    <Card className="space-y-1 p-3">
      <Badge tone={tone}>{label}</Badge>
      <p className="text-caption text-ink-3">
        {t("backtest.breakdownTrades", {
          count: formatNumber(breakdown.trades, language),
        })}
      </p>
      <p className="text-headline font-semibold text-ink-1 tabular-nums" dir="ltr">
        {signedMoney(toNumber(breakdown.net_pnl), language)}
      </p>
      <p className="text-caption text-ink-3">
        {t("backtest.breakdownWinRate", {
          value: percent(toNumber(breakdown.win_rate), language),
        })}
      </p>
      <p className="text-caption text-ink-3">
        {t("backtest.breakdownWins", {
          count: formatNumber(breakdown.wins, language),
        })}
      </p>
    </Card>
  );
}

function BreakdownTable({
  rows,
  language,
}: {
  rows: { label: string; breakdown: BreakdownDto }[];
  language: Language;
}) {
  const { t } = useTranslation();
  return (
    <div className="space-y-1">
      <div className="grid grid-cols-[1fr_2.5rem_3.5rem_4.5rem] gap-2 text-caption text-ink-3">
        <span />
        <span className="text-end">{t("backtest.tradesLabel")}</span>
        <span className="text-end">{t("backtest.winRate")}</span>
        <span className="text-end">{t("backtest.netPnl")}</span>
      </div>
      {rows.map((row) => (
        <div
          key={row.label}
          className="grid grid-cols-[1fr_2.5rem_3.5rem_4.5rem] items-baseline gap-2 text-caption"
        >
          <span className="text-ink-2">{row.label}</span>
          <span className="text-end text-ink-1 tabular-nums" dir="ltr">
            {formatNumber(row.breakdown.trades, language)}
          </span>
          <span className="text-end text-ink-1 tabular-nums" dir="ltr">
            {percent(toNumber(row.breakdown.win_rate), language)}
          </span>
          <span
            className={`text-end tabular-nums ${
              (toNumber(row.breakdown.net_pnl) ?? 0) < 0 ? "text-negative" : "text-positive"
            }`}
            dir="ltr"
          >
            {money(toNumber(row.breakdown.net_pnl), language)}
          </span>
        </div>
      ))}
    </div>
  );
}
