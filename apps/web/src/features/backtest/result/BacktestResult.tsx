/** Finished backtest overview: hero, KPIs, equity/drawdown and monthly heatmap. */

import { ArrowLeft } from "lucide-react";
import type { TFunction } from "i18next";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { Tabs } from "../../../design/primitives/Tabs";
import { formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import { ApiError } from "../../../lib/api";
import { AnalysisTab } from "./AnalysisTab";
import { EquityChart } from "./EquityChart";
import { money, percent, ratio, signedMoney, toNumber } from "./metrics";
import { PriceSection } from "./PriceSection";
import { ShareButton } from "./ShareButton";
import { TradesTab } from "./TradesTab";
import type { BacktestResultDto, ResultClient } from "./types";

interface BacktestResultProps {
  client: ResultClient;
  token: string;
  runId: string;
}

type LoadState = "loading" | "error" | "missing" | "ready";

export function BacktestResult({ client, token, runId }: BacktestResultProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [load, setLoad] = useState<LoadState>("loading");
  const [data, setData] = useState<BacktestResultDto | null>(null);
  const [reload, setReload] = useState(0);
  const [tab, setTab] = useState("overview");

  useEffect(() => {
    let active = true;
    client
      .result(token, runId)
      .then((response) => {
        if (active) {
          setData(response);
          setLoad("ready");
        }
      })
      .catch((error: unknown) => {
        if (!active) {
          return;
        }
        setLoad(error instanceof ApiError && error.status === 404 ? "missing" : "error");
      });
    return () => {
      active = false;
    };
  }, [client, reload, runId, token]);

  if (load === "loading") {
    return <StateView state="loading" title={t("backtest.resultLoading")} />;
  }
  if (load === "error" || load === "missing" || data === null) {
    return (
      <StateView
        state="error"
        title={t(load === "missing" ? "backtest.notFoundTitle" : "backtest.resultErrorTitle")}
        description={t(load === "missing" ? "backtest.notFoundBody" : "backtest.resultErrorBody")}
        actionLabel={t(load === "missing" ? "backtest.newRun" : "backtest.retry")}
        onAction={
          load === "missing"
            ? () => navigate("/backtest")
            : () => {
                setLoad("loading");
                setReload((current) => current + 1);
              }
        }
      />
    );
  }

  const summary = data.summary;
  const net = toNumber(summary.net_profit);
  const finalEquity = toNumber(summary.final_equity);
  const initialBalance = toNumber(summary.initial_balance);
  const drawdownPct = toNumber(summary.max_drawdown_pct);
  const drawdownAbs = toNumber(summary.max_drawdown);
  const exposure = toNumber(summary.exposure);
  const holding = toNumber(summary.avg_holding_minutes);
  const points = data.equity.points
    .map((point) => ({ time: point.time, equity: toNumber(point.equity) ?? 0 }))
    .filter((point) => Number.isFinite(point.equity));

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <Button
          variant="ghost"
          size="sm"
          leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
          onClick={() => navigate(`/backtest/${runId}`)}
        >
          {t("backtest.resultBack")}
        </Button>
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate(`/backtest/compare?first=${runId}`)}
          >
            {t("backtest.compareTitle")}
          </Button>
          <ShareButton summary={summary} runId={runId} language={language} />
          <Badge tone="positive">{t("backtest.resultBadge")}</Badge>
        </div>
      </div>
      <Card className="space-y-2">
        <p className="text-caption text-ink-3">
          {summary.symbol} · {summary.timeframe} ·{" "}
          {t("backtest.resultBars", { bars: formatNumber(summary.bars, language) })}
        </p>
        <p className="text-caption text-ink-3">{t("backtest.netProfit")}</p>
        <p className="text-number-hero text-ink-1">
          <span
            className={
              net !== null && net < 0
                ? "text-negative"
                : net !== null && net > 0
                  ? "text-positive"
                  : "text-ink-1"
            }
            dir="ltr"
          >
            {signedMoney(net, language)}
          </span>
        </p>
        <p className="text-body text-ink-2">
          {t("backtest.resultReturn", {
            value: percent(toNumber(summary.return_pct), language, true),
          })}
        </p>
        <dl className="grid grid-cols-2 gap-2 pt-1 text-caption">
          <div>
            <dt className="text-ink-3">{t("backtest.resultFinalEquity")}</dt>
            <dd className="font-semibold text-ink-1 tabular-nums" dir="ltr">
              {money(finalEquity, language)}
            </dd>
          </div>
          <div>
            <dt className="text-ink-3">{t("backtest.resultInitialBalance")}</dt>
            <dd className="font-semibold text-ink-1 tabular-nums" dir="ltr">
              {money(initialBalance, language)}
            </dd>
          </div>
        </dl>
      </Card>

      <Tabs
        label={t("backtest.resultTabs")}
        value={tab}
        onChange={setTab}
        items={[
          { id: "overview", label: t("backtest.tabOverview") },
          { id: "trades", label: t("backtest.tabTrades") },
          { id: "analysis", label: t("backtest.tabAnalysis") },
        ]}
        className="w-full"
      />

      <div role="tabpanel" aria-label={t("backtest.resultTabs")}>
        {tab === "trades" ? (
          <TradesTab
            client={client}
            token={token}
            runId={runId}
            language={language}
            total={data.trades_total}
          />
        ) : tab === "analysis" ? (
          <AnalysisTab summary={summary} language={language} />
        ) : (
          <>
            <section aria-label={t("backtest.kpiSection")} className="grid grid-cols-2 gap-3">
              <Kpi
                label={t("backtest.resultMaxDrawdown")}
                value={percent(drawdownPct === null ? null : -Math.abs(drawdownPct), language)}
                hint={money(drawdownAbs === null ? null : -Math.abs(drawdownAbs), language)}
              />
              <Kpi label={t("backtest.sharpe")} value={ratio(toNumber(summary.sharpe), language)} />
              <Kpi
                label={t("backtest.sortino")}
                value={ratio(toNumber(summary.sortino), language)}
              />
              <Kpi
                label={t("backtest.profitFactor")}
                value={ratio(toNumber(summary.profit_factor), language)}
              />
              <Kpi
                label={t("backtest.expectancy")}
                value={money(toNumber(summary.expectancy), language)}
              />
              <Kpi
                label={t("backtest.winRate")}
                value={percent(toNumber(summary.win_rate), language)}
              />
              <Kpi
                label={t("backtest.avgWin")}
                value={money(toNumber(summary.avg_win), language)}
              />
              <Kpi
                label={t("backtest.avgLoss")}
                value={money(toNumber(summary.avg_loss), language)}
              />
              <Kpi
                label={t("backtest.tradesLabel")}
                value={formatNumber(summary.trade_count, language)}
              />
              <Kpi label={t("backtest.avgHolding")} value={durationLabel(holding, language, t)} />
              <Kpi
                label={t("backtest.exposure")}
                value={percent(exposure === null ? null : exposure * 100, language)}
              />
            </section>

            <Card className="space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-body font-semibold text-ink-1">
                    {t("backtest.equityTitle")}
                  </h2>
                  <p className="text-caption text-ink-3">{t("backtest.equitySubtitle")}</p>
                </div>
                <Badge tone="neutral">{t("backtest.drawdownBadge")}</Badge>
              </div>
              <EquityChart
                points={points}
                label={t("backtest.equityChartLabel")}
                emptyLabel={t("backtest.equityEmpty")}
                language={language}
              />
              {data.equity.downsampled && (
                <p className="text-caption text-ink-3">
                  {t("backtest.downsampled", {
                    shown: formatNumber(points.length, language),
                    total: formatNumber(data.equity.total_points, language),
                    stride: formatNumber(data.equity.stride, language),
                  })}
                </p>
              )}
            </Card>

            <PriceSection client={client} token={token} runId={runId} language={language} />

            <Card className="space-y-3">
              <div>
                <h2 className="text-body font-semibold text-ink-1">{t("backtest.monthlyTitle")}</h2>
                <p className="text-caption text-ink-3">{t("backtest.monthlySubtitle")}</p>
              </div>
              <MonthlyHeatmap monthly={summary.monthly ?? {}} language={language} />
            </Card>
          </>
        )}
      </div>

      <p className="break-all text-caption text-ink-3" dir="ltr">
        {t("backtest.dataVersion")} {data.data_version ?? "—"}
      </p>
    </div>
  );
}

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card className="space-y-1 p-3">
      <p className="text-caption text-ink-3">{label}</p>
      <p className="text-headline font-semibold text-ink-1 tabular-nums" dir="ltr">
        {value}
      </p>
      {hint && (
        <p className="text-caption text-ink-3 tabular-nums" dir="ltr">
          {hint}
        </p>
      )}
    </Card>
  );
}

function MonthlyHeatmap({
  monthly,
  language,
}: {
  monthly: Record<string, string>;
  language: Language;
}) {
  const { t } = useTranslation();
  const entries = Object.entries(monthly).sort(([left], [right]) => left.localeCompare(right));
  if (entries.length === 0) {
    return <p className="text-caption text-ink-3">{t("backtest.monthlyEmpty")}</p>;
  }
  const maximum = Math.max(...entries.map(([, value]) => Math.abs(toNumber(value) ?? 0)), 0.0001);
  const formatter = new Intl.DateTimeFormat(language === "fa" ? "fa-IR" : "en-US", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });

  return (
    <div role="list" aria-label={t("backtest.monthlyTitle")} className="grid grid-cols-3 gap-2">
      {entries.map(([month, value]) => {
        const amount = toNumber(value) ?? 0;
        const intensity = Math.abs(amount) / maximum;
        const tone =
          amount > 0
            ? intensity > 0.66
              ? "bg-positive/25"
              : intensity > 0.33
                ? "bg-positive/15"
                : "bg-positive-soft"
            : amount < 0
              ? intensity > 0.66
                ? "bg-negative/25"
                : intensity > 0.33
                  ? "bg-negative/15"
                  : "bg-negative-soft"
              : "bg-surface-2";
        const textTone = amount > 0 ? "text-positive" : amount < 0 ? "text-negative" : "text-ink-1";
        return (
          <div key={month} role="listitem" className={`rounded-input p-2 ${tone}`}>
            <p className="text-caption text-ink-3 tabular-nums" dir="ltr">
              {formatter.format(new Date(`${month}-01T00:00:00Z`))}
            </p>
            <p className={`text-caption font-semibold tabular-nums ${textTone}`} dir="ltr">
              {amount > 0 ? "+" : ""}
              {formatNumber(amount, language)}
            </p>
          </div>
        );
      })}
    </div>
  );
}

function durationLabel(minutes: number | null, language: Language, t: TFunction): string {
  if (minutes === null) {
    return "—";
  }
  const total = Math.round(minutes);
  const hours = Math.floor(total / 60);
  const rest = total % 60;
  if (hours > 0) {
    return t("backtest.durationHours", {
      hours: formatNumber(hours, language),
      minutes: formatNumber(rest, language),
    });
  }
  return t("backtest.durationMinutes", { minutes: formatNumber(rest, language) });
}
