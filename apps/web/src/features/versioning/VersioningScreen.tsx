/** Version update, history, upgrade and rollback screen. */

import { ArrowLeft, History } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { useFocusTrap } from "../../design/useFocusTrap";
import { ApiError } from "../../lib/api";
import { formatDateTime } from "../../lib/format";
import { runningBacktestClient } from "../backtest/client";
import type { RunningBacktestClient } from "../backtest/types";
import type { Language } from "../strategies/types";
import { ComparePeriodDialog } from "./ComparePeriodDialog";
import { CompareRuns } from "./CompareRuns";
import { UpdateCard } from "./UpdateCard";
import type { UpdateCard as UpdateRecord, VersionHistoryItem, VersioningClient } from "./types";

interface VersioningScreenProps {
  client: VersioningClient;
  token: string;
  instanceId: string;
  statusClient?: RunningBacktestClient;
}

type Status = "loading" | "ready" | "error";
type Pending = "upgrade" | "rollback" | null;

export function VersioningScreen({
  client,
  token,
  instanceId,
  statusClient = runningBacktestClient,
}: VersioningScreenProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<Status>("loading");
  const [update, setUpdate] = useState<UpdateRecord | null>(null);
  const [history, setHistory] = useState<VersionHistoryItem[]>([]);
  const [pending, setPending] = useState<Pending>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const [both, setBoth] = useState<{ current: string; candidate: string } | null>(null);
  const [periodOpen, setPeriodOpen] = useState(false);
  const confirmRef = useRef<HTMLDivElement>(null);

  useFocusTrap(pending !== null, confirmRef, busy ? undefined : () => setPending(null));

  useEffect(() => {
    let active = true;
    Promise.all([client.update(token, instanceId), client.history(token, instanceId)])
      .then(([card, log]) => {
        if (active) {
          setUpdate(card);
          setHistory(log.items);
          setStatus("ready");
        }
      })
      .catch(() => {
        if (active) {
          setStatus("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, instanceId, reload, token]);

  const openCompare = useCallback(
    (currentId: string, candidateId: string) => {
      navigate(`/backtest/compare?first=${currentId}&second=${candidateId}`);
    },
    [navigate],
  );

  if (status === "loading") {
    return <StateView state="loading" title={t("versioning.loading")} />;
  }
  if (status === "error" || update === null) {
    return (
      <StateView
        state="error"
        title={t("versioning.errorTitle")}
        description={t("versioning.errorBody")}
        actionLabel={t("versioning.retry")}
        onAction={() => {
          setStatus("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  const canRollback = history.some((item) => item.action === "upgrade");
  const run = async () => {
    if (pending === null) {
      return;
    }
    setBusy(true);
    setFailed(false);
    try {
      if (pending === "upgrade" && update.latest_version_id) {
        await client.upgrade(token, instanceId, update.latest_version_id);
      } else {
        await client.rollback(token, instanceId);
      }
      setPending(null);
      setStatus("loading");
      setReload((value) => value + 1);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const startBoth = async (start?: string, end?: string) => {
    setBusy(true);
    setFailed(false);
    try {
      const result = await client.compareVersions(
        token,
        instanceId,
        start && end ? { start, end } : undefined,
      );
      setBoth({ current: result.current_run_id, candidate: result.candidate_run_id });
      setPeriodOpen(false);
    } catch (error) {
      if (
        error instanceof ApiError &&
        error.status === 409 &&
        error.details?.reason === "no_previous_run"
      ) {
        setPeriodOpen(true);
      } else {
        setFailed(true);
      }
    } finally {
      setBusy(false);
    }
  };

  if (both !== null) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
          onClick={() => navigate(-1)}
        >
          {t("versioning.back")}
        </Button>
        <CompareRuns
          currentRunId={both.current}
          candidateRunId={both.candidate}
          token={token}
          statusClient={statusClient}
          onBothDone={openCompare}
          onRetry={() => {
            setBoth(null);
            setFailed(false);
          }}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
        onClick={() => navigate(-1)}
      >
        {t("versioning.back")}
      </Button>

      <UpdateCard
        update={update}
        language={language}
        busy={busy}
        canRollback={canRollback}
        onUpgrade={() => setPending("upgrade")}
        onRollback={() => setPending("rollback")}
        onBacktestBoth={() => void startBoth()}
      />

      <Card className="space-y-2">
        <div className="flex items-center gap-2">
          <History size={18} className="text-ink-3" aria-hidden />
          <h2 className="text-headline text-ink-1">{t("versioning.historyTitle")}</h2>
        </div>
        {history.length === 0 ? (
          <p className="py-4 text-center text-body text-ink-3">{t("versioning.noHistory")}</p>
        ) : (
          history
            .slice()
            .reverse()
            .map((item, index) => (
              <ListRow
                key={`${item.created_at}-${index}`}
                leading={
                  <Badge tone={item.action === "rollback" ? "warning" : "info"}>
                    {t(`versioning.actions.${item.action}`)}
                  </Badge>
                }
                title={
                  item.from_version ? `${item.from_version} → ${item.to_version}` : item.to_version
                }
                subtitle={formatDateTime(new Date(item.created_at), language)}
              />
            ))
        )}
      </Card>

      {failed && (
        <Banner tone="negative" title={t("versioning.actionError")}>
          {t("versioning.errorBody")}
        </Banner>
      )}

      {periodOpen && (
        <ComparePeriodDialog
          busy={busy}
          onCancel={() => setPeriodOpen(false)}
          onSubmit={(start, end) => void startBoth(start, end)}
        />
      )}

      {pending !== null && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-4"
          role="presentation"
          onClick={() => {
            if (!busy) {
              setPending(null);
            }
          }}
        >
          <div
            ref={confirmRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="version-confirm-title"
            tabIndex={-1}
            className="w-full max-w-[430px] rounded-card border border-line bg-surface-1 p-5 shadow-xl"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="version-confirm-title" className="text-headline font-semibold text-ink-1">
              {t(`versioning.confirm.${pending}.title`)}
            </h2>
            <p className="mt-2 text-body text-ink-2">{t(`versioning.confirm.${pending}.body`)}</p>
            <Button className="mt-4" fullWidth disabled={busy} onClick={() => void run()}>
              {busy ? t("versioning.working") : t(`versioning.confirm.${pending}.action`)}
            </Button>
            <Button
              className="mt-2"
              fullWidth
              variant="ghost"
              disabled={busy}
              onClick={() => setPending(null)}
            >
              {t("versioning.cancel")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
