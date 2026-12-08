/** Poll both version backtests and hand off to Compare when done. */

import { ArrowRightLeft, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import type { BacktestStatus, RunStatus, RunningBacktestClient } from "../backtest/types";

interface CompareRunsProps {
  currentRunId: string;
  candidateRunId: string;
  token: string;
  statusClient: RunningBacktestClient;
  onBothDone: (currentRunId: string, candidateRunId: string) => void;
  onRetry: () => void;
}

const STATUS_KEY: Record<RunStatus, string> = {
  queued: "backtest.queuedBadge",
  running: "backtest.runningBadge",
  done: "backtest.doneBadge",
  failed: "backtest.failedBadge",
  canceled: "backtest.canceledBadge",
};

const TONE: Record<RunStatus, "neutral" | "info" | "positive" | "negative" | "warning"> = {
  queued: "neutral",
  running: "info",
  done: "positive",
  failed: "negative",
  canceled: "warning",
};

function terminal(status: RunStatus | undefined): boolean {
  return status === "failed" || status === "canceled";
}

export function CompareRuns({
  currentRunId,
  candidateRunId,
  token,
  statusClient,
  onBothDone,
  onRetry,
}: CompareRunsProps) {
  const { t } = useTranslation();
  const [current, setCurrent] = useState<BacktestStatus | null>(null);
  const [candidate, setCandidate] = useState<BacktestStatus | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let stopped = false;
    let handedOff = false;

    const load = async () => {
      if (stopped) {
        return;
      }
      try {
        const [nextCurrent, nextCandidate] = await Promise.all([
          statusClient.status(token, currentRunId),
          statusClient.status(token, candidateRunId),
        ]);
        if (!active) {
          return;
        }
        setCurrent(nextCurrent);
        setCandidate(nextCandidate);
        if (terminal(nextCurrent.status) || terminal(nextCandidate.status)) {
          stopped = true;
          setFailed(true);
        } else if (nextCurrent.status === "done" && nextCandidate.status === "done" && !handedOff) {
          handedOff = true;
          stopped = true;
          onBothDone(currentRunId, candidateRunId);
        }
      } catch {
        if (active) {
          stopped = true;
          setFailed(true);
        }
      }
    };

    void load();
    const timer = setInterval(() => void load(), 1500);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [candidateRunId, currentRunId, onBothDone, statusClient, token]);

  return (
    <Card className="space-y-3">
      <div className="flex items-center gap-2">
        <ArrowRightLeft size={18} className="text-accent" aria-hidden />
        <h2 className="text-headline text-ink-1">{t("versioning.compareRunningTitle")}</h2>
      </div>
      <p className="text-body text-ink-2">{t("versioning.compareRunningBody")}</p>
      <div className="space-y-2">
        <RunRow label={t("versioning.compareCurrent")} run={current} />
        <RunRow label={t("versioning.compareCandidate")} run={candidate} />
      </div>
      {failed ? (
        <>
          <Banner tone="negative" title={t("versioning.compareFailedTitle")}>
            {t("versioning.compareFailedBody")}
          </Banner>
          <Button
            fullWidth
            variant="secondary"
            leadingIcon={<RotateCcw size={16} aria-hidden />}
            onClick={onRetry}
          >
            {t("versioning.compareRetry")}
          </Button>
        </>
      ) : (
        <p className="text-caption text-ink-3">{t("versioning.compareWaiting")}</p>
      )}
    </Card>
  );
}

function RunRow({ label, run }: { label: string; run: BacktestStatus | null }) {
  const { t } = useTranslation();
  const status = run?.status;
  return (
    <div className="flex items-center justify-between gap-3 rounded-card bg-surface-2 px-3 py-2">
      <span className="text-body text-ink-1">{label}</span>
      <div className="flex items-center gap-2">
        {status === "running" && (
          <span className="text-caption tabular-nums text-ink-3">{run?.progress ?? 0}%</span>
        )}
        <Badge tone={status ? TONE[status] : "neutral"}>
          {status ? t(STATUS_KEY[status]) : t("versioning.compareStarting")}
        </Badge>
      </div>
    </div>
  );
}
