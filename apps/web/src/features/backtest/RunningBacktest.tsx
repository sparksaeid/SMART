/** Running backtest: live progress, simulated date, equity preview, ETA and cancel. */

import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { ProgressRing } from "../../design/primitives/ProgressRing";
import { Sparkline } from "../../design/primitives/Sparkline";
import { formatDateTime, formatNumber } from "../../lib/format";
import type { Language } from "../../lib/i18n";
import type { RunningBacktestClient, RunStatus } from "./types";
import { useRunProgress } from "./useRunProgress";

const STATUS_COPY: Record<RunStatus, { label: string; title: string; body: string }> = {
  queued: {
    label: "backtest.queuedBadge",
    title: "backtest.queuedTitle",
    body: "backtest.queuedBodyRunning",
  },
  running: {
    label: "backtest.runningBadge",
    title: "backtest.runningTitle",
    body: "backtest.runningBody",
  },
  done: {
    label: "backtest.doneBadge",
    title: "backtest.doneTitle",
    body: "backtest.doneBody",
  },
  failed: {
    label: "backtest.failedBadge",
    title: "backtest.failedTitle",
    body: "backtest.failedBody",
  },
  canceled: {
    label: "backtest.canceledBadge",
    title: "backtest.canceledTitle",
    body: "backtest.canceledBody",
  },
};

const TONES: Record<RunStatus, "neutral" | "info" | "positive" | "negative" | "warning"> = {
  queued: "neutral",
  running: "info",
  done: "positive",
  failed: "negative",
  canceled: "warning",
};

interface RunningBacktestProps {
  client: RunningBacktestClient;
  token: string;
  runId: string;
}

export function RunningBacktest({ client, token, runId }: RunningBacktestProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const run = useRunProgress(client, token, runId);
  const [confirming, setConfirming] = useState(false);

  if (run.load === "loading") {
    return <StateView state="loading" title={t("backtest.runningLoading")} />;
  }
  if (run.load === "error") {
    return (
      <StateView
        state="error"
        title={t("backtest.loadErrorTitle")}
        description={t("backtest.loadErrorBody")}
        actionLabel={t("backtest.retry")}
        onAction={run.retry}
      />
    );
  }
  if (run.load === "missing" || !run.status) {
    return (
      <StateView
        state="error"
        title={t("backtest.notFoundTitle")}
        description={t("backtest.notFoundBody")}
        actionLabel={t("backtest.newRun")}
        onAction={() => navigate("/backtest")}
      />
    );
  }

  const status = run.status.status;
  const active = status === "queued" || status === "running";
  const copy = STATUS_COPY[status];
  const eta = etaSeconds(run.progress, run.previewStartedAt);
  const etaText =
    status === "queued"
      ? t("backtest.etaWaiting")
      : eta === null
        ? t("backtest.etaCalculating")
        : eta <= 5
          ? t("backtest.etaAlmost")
          : t("backtest.etaValue", {
              minutes: formatNumber(Math.floor(eta / 60), language),
              seconds: formatNumber(eta % 60, language),
            });
  const lastEquity = run.equity.at(-1);

  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-title text-ink-1">{t(copy.title)}</h1>
            <p className="mt-1 break-all text-caption text-ink-3" dir="ltr">
              {t("backtest.runLabel")} {runId}
            </p>
          </div>
          <Badge tone={TONES[status]} dot={active}>
            {t(copy.label)}
          </Badge>
        </div>
        <p className="text-body text-ink-2">{t(copy.body)}</p>
      </Card>

      {run.reconnecting && <Banner tone="info" title={t("backtest.reconnecting")} />}

      {active && (
        <Card className="space-y-4">
          <div className="flex items-center gap-4">
            <ProgressRing value={run.progress} label={t("backtest.progressLabel")} size={88} />
            <dl className="min-w-0 flex-1 space-y-3">
              <MetricRow
                label={t("backtest.simulatedLabel")}
                value={
                  run.simulatedAt
                    ? formatDateTime(new Date(run.simulatedAt), language)
                    : t("backtest.notYet")
                }
              />
              <MetricRow label={t("backtest.etaLabel")} value={etaText} />
            </dl>
          </div>
          <div className="space-y-1">
            <div className="flex items-baseline justify-between gap-3">
              <span className="text-caption text-ink-3">{t("backtest.equityLabel")}</span>
              <span className="text-headline font-semibold text-ink-1 tabular-nums" dir="ltr">
                {lastEquity !== undefined ? `${formatNumber(lastEquity, language)} USD` : "â€”"}
              </span>
            </div>
            {run.equity.length > 0 ? (
              <Sparkline values={run.equity} label={t("backtest.previewLabel")} />
            ) : (
              <p className="text-caption text-ink-3">{t("backtest.previewEmpty")}</p>
            )}
          </div>
        </Card>
      )}

      {status === "done" && <TerminalMetrics summary={run.status.summary} language={language} />}

      {active && (
        <Card className="space-y-3">
          {confirming ? (
            <>
              <h2 className="text-body font-semibold text-ink-1">
                {t("backtest.cancelConfirmTitle")}
              </h2>
              <p className="text-caption text-ink-2">{t("backtest.cancelConfirmBody")}</p>
              <div className="flex gap-2">
                <Button variant="secondary" fullWidth onClick={() => setConfirming(false)}>
                  {t("backtest.cancelKeep")}
                </Button>
                <Button
                  variant="danger"
                  fullWidth
                  disabled={run.canceling}
                  onClick={async () => {
                    setConfirming(false);
                    await run.cancel();
                  }}
                >
                  {run.canceling ? t("backtest.canceling") : t("backtest.cancelConfirm")}
                </Button>
              </div>
            </>
          ) : (
            <Button
              variant="secondary"
              fullWidth
              disabled={run.canceling}
              onClick={() => setConfirming(true)}
            >
              {run.canceling ? t("backtest.canceling") : t("backtest.cancel")}
            </Button>
          )}
          {run.cancelFailed && (
            <p role="alert" className="text-caption text-negative">
              {t("backtest.cancelFailed")}
            </p>
          )}
        </Card>
      )}

      {status === "done" && (
        <Button fullWidth onClick={() => navigate(`/backtest/${runId}/result`)}>
          {t("backtest.openResult")}
        </Button>
      )}

      {!active && (
        <Button
          variant={status === "done" ? "secondary" : "primary"}
          fullWidth
          onClick={() => navigate("/backtest")}
        >
          {t("backtest.newRun")}
        </Button>
      )}
    </div>
  );
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="text-caption text-ink-3">{label}</dt>
      <dd className="text-caption font-semibold text-ink-1 tabular-nums" dir="auto">
        {value}
      </dd>
    </div>
  );
}

function TerminalMetrics({
  summary,
  language,
}: {
  summary: Record<string, unknown> | null;
  language: Language;
}) {
  const { t } = useTranslation();
  if (!summary) {
    return null;
  }
  const net = typeof summary.net_profit === "string" ? Number(summary.net_profit) : null;
  const trades = typeof summary.trade_count === "number" ? summary.trade_count : null;
  if (net === null && trades === null) {
    return null;
  }
  return (
    <Card className="grid grid-cols-2 gap-3 text-center">
      {net !== null && Number.isFinite(net) && (
        <div>
          <p className="text-caption text-ink-3">{t("backtest.netProfit")}</p>
          <p
            className={`text-headline font-semibold tabular-nums ${
              net >= 0 ? "text-positive" : "text-negative"
            }`}
            dir="ltr"
          >
            {net > 0 ? "+" : ""}
            {formatNumber(net, language)} USD
          </p>
        </div>
      )}
      {trades !== null && (
        <div>
          <p className="text-caption text-ink-3">{t("backtest.tradesLabel")}</p>
          <p className="text-headline font-semibold text-ink-1 tabular-nums" dir="ltr">
            {formatNumber(trades, language)}
          </p>
        </div>
      )}
    </Card>
  );
}

function etaSeconds(progress: number, startedAt: number | null): number | null {
  if (progress <= 0 || progress >= 100 || startedAt === null) {
    return null;
  }
  const elapsed = (Date.now() - startedAt) / 1000;
  return Math.max(0, Math.round(elapsed * (100 / progress - 1)));
}
