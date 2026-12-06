/** Compare two finished runs: selection, equity overlay and metric deltas. */

import { ArrowLeft } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router-dom";

import { EmptyState } from "../../../design/EmptyState";
import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { Chip } from "../../../design/primitives/Chip";
import { formatDate, formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import type { BacktestStatus } from "../types";
import { compareClient, type CompareClient } from "./compareClient";
import { CompareChart } from "./CompareChart";
import { money, percent, ratio, signedMoney, toNumber } from "./metrics";
import type { BacktestResultDto, CompareRunDto, CompareResponseDto } from "./types";

const METRICS = [
  "net_profit",
  "return_pct",
  "max_drawdown_pct",
  "sharpe",
  "sortino",
  "profit_factor",
  "win_rate",
  "expectancy",
  "trade_count",
] as const;

type Metric = (typeof METRICS)[number];
type MetricKind = "money" | "percent" | "ratio" | "count";

const KINDS: Record<Metric, MetricKind> = {
  net_profit: "money",
  return_pct: "percent",
  max_drawdown_pct: "percent",
  sharpe: "ratio",
  sortino: "ratio",
  profit_factor: "ratio",
  win_rate: "percent",
  expectancy: "money",
  trade_count: "count",
};

interface CompareProps {
  client?: CompareClient;
  token: string;
}

interface Comparison {
  response: CompareResponseDto;
  results: [BacktestResultDto, BacktestResultDto];
}

export function Compare({ client = compareClient, token }: CompareProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const initialFirst = useMemo(() => params.get("first"), [params]);
  const [runs, setRuns] = useState<BacktestStatus[]>([]);
  const [load, setLoad] = useState<"loading" | "error" | "ready">("loading");
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [comparing, setComparing] = useState(false);
  const [compareFailed, setCompareFailed] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    client
      .listRuns(token)
      .then((page) => {
        if (!active) {
          return;
        }
        const done = page.items.filter((run) => run.status === "done");
        setRuns(done);
        if (initialFirst && done.some((run) => run.id === initialFirst)) {
          setSelected([initialFirst]);
        }
        setLoad("ready");
      })
      .catch(() => {
        if (active) {
          setLoad("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, initialFirst, reload, token]);

  const toggle = (runId: string) => {
    setComparison(null);
    setCompareFailed(false);
    setSelected((current) => {
      if (current.includes(runId)) {
        return current.filter((id) => id !== runId);
      }
      return current.length >= 2 ? current : [...current, runId];
    });
  };

  const compare = async () => {
    if (selected.length !== 2) {
      return;
    }
    setComparing(true);
    setCompareFailed(false);
    try {
      const response = await client.compare(token, selected);
      const results = await Promise.all(selected.map((runId) => client.result(token, runId)));
      setComparison({ response, results: [results[0], results[1]] });
    } catch {
      setCompareFailed(true);
    } finally {
      setComparing(false);
    }
  };

  if (load === "loading") {
    return <StateView state="loading" title={t("backtest.compareLoading")} />;
  }
  if (load === "error") {
    return (
      <StateView
        state="error"
        title={t("backtest.compareErrorTitle")}
        description={t("backtest.compareErrorBody")}
        actionLabel={t("backtest.retry")}
        onAction={() => {
          setLoad("loading");
          setReload((current) => current + 1);
        }}
      />
    );
  }
  if (runs.length === 0) {
    return (
      <Card>
        <EmptyState
          title={t("backtest.compareEmptyTitle")}
          description={t("backtest.compareEmptyBody")}
          actionLabel={t("backtest.newRun")}
          onAction={() => navigate("/backtest")}
        />
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <Button
          variant="ghost"
          size="sm"
          leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
          onClick={() => navigate("/backtest")}
        >
          {t("backtest.compareBack")}
        </Button>
        <Badge tone="accent">{t("backtest.compareBadge")}</Badge>
      </div>
      <header>
        <h1 className="text-title text-ink-1">{t("backtest.compareTitle")}</h1>
        <p className="mt-1 text-body text-ink-2">{t("backtest.compareSubtitle")}</p>
      </header>

      <Card className="space-y-3">
        <div>
          <h2 className="text-body font-semibold text-ink-1">{t("backtest.compareSelection")}</h2>
          <p className="text-caption text-ink-3">{t("backtest.compareHint")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {runs.map((run) => (
            <Chip key={run.id} selected={selected.includes(run.id)} onClick={() => toggle(run.id)}>
              <span dir="ltr">#{run.id.slice(0, 8)}</span>
              <span className="ms-2 text-ink-3">
                {run.summary ? signedMoney(toNumber(run.summary.net_profit), language) : "—"}
              </span>
              <span className="ms-2 text-ink-3">
                {formatDate(new Date(run.created_at), language)}
              </span>
            </Chip>
          ))}
        </div>
        <Button fullWidth disabled={selected.length !== 2 || comparing} onClick={compare}>
          {comparing ? t("backtest.compareRunning") : t("backtest.compareAction")}
        </Button>
        {compareFailed && (
          <Banner tone="negative" title={t("backtest.compareFailedTitle")}>
            {t("backtest.compareFailedBody")}
          </Banner>
        )}
      </Card>

      {comparison && (
        <>
          <Card className="space-y-3">
            <div>
              <h2 className="text-body font-semibold text-ink-1">
                {t("backtest.compareChartTitle")}
              </h2>
              <p className="text-caption text-ink-3">{t("backtest.compareChartSubtitle")}</p>
            </div>
            <CompareChart
              series={[
                {
                  label: runLabel(comparison.response.runs[0]),
                  points: comparison.results[0].equity.points,
                },
                {
                  label: runLabel(comparison.response.runs[1]),
                  points: comparison.results[1].equity.points,
                },
              ]}
              label={t("backtest.compareChartLabel")}
              emptyLabel={t("backtest.compareChartEmpty")}
            />
          </Card>

          <Card className="space-y-2">
            <h2 className="text-body font-semibold text-ink-1">
              {t("backtest.compareDeltaTitle")}
            </h2>
            <div className="grid grid-cols-[1.4fr_1fr_1fr_1fr] gap-2 text-caption text-ink-3">
              <span>{t("backtest.compareMetric")}</span>
              <span className="text-end">{t("backtest.compareRunA")}</span>
              <span className="text-end">{t("backtest.compareRunB")}</span>
              <span className="text-end">{t("backtest.compareDelta")}</span>
            </div>
            {METRICS.map((metric) => {
              const delta = comparison.response.deltas[metric];
              return (
                <div
                  key={metric}
                  className="grid grid-cols-[1.4fr_1fr_1fr_1fr] items-baseline gap-2 text-caption"
                >
                  <span className="text-ink-2">{t(`backtest.metrics.${metric}`)}</span>
                  <span className="text-end text-ink-1 tabular-nums" dir="ltr">
                    {formatMetric(metric, delta?.first, language)}
                  </span>
                  <span className="text-end text-ink-1 tabular-nums" dir="ltr">
                    {formatMetric(metric, delta?.second, language)}
                  </span>
                  <span className="text-end font-semibold text-ink-1 tabular-nums" dir="ltr">
                    {formatDelta(metric, delta?.delta, language)}
                  </span>
                </div>
              );
            })}
          </Card>

          <Button
            variant="secondary"
            fullWidth
            onClick={() => {
              setComparison(null);
              setSelected([]);
            }}
          >
            {t("backtest.compareAnother")}
          </Button>
        </>
      )}

      {!comparison && selected.length < 2 && (
        <p className="text-center text-caption text-ink-3">{t("backtest.compareSelectTwo")}</p>
      )}
    </div>
  );
}

function runLabel(run: CompareRunDto | undefined): string {
  if (!run) {
    return "—";
  }
  return `${run.symbol} · ${run.timeframe} · #${run.run_id.slice(0, 8)}`;
}

function formatMetric(
  metric: Metric,
  value: string | null | undefined,
  language: Language,
): string {
  const parsed = toNumber(value);
  if (parsed === null) {
    return "—";
  }
  switch (KINDS[metric]) {
    case "money":
      return money(parsed, language);
    case "percent":
      return percent(parsed, language);
    case "count":
      return formatNumber(parsed, language);
    case "ratio":
      return ratio(parsed, language);
  }
}

function formatDelta(metric: Metric, value: string | null | undefined, language: Language): string {
  const parsed = toNumber(value);
  if (parsed === null) {
    return "—";
  }
  switch (KINDS[metric]) {
    case "money":
      return signedMoney(parsed, language);
    case "percent":
      return percent(parsed, language, true);
    case "count":
    case "ratio":
      return `${parsed > 0 ? "+" : ""}${formatNumber(parsed, language)}`;
  }
}
