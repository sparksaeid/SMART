/** Paper instance detail: PAPER badge, equity, positions, controls and decisions. */

import { ArrowLeft, Gauge, Layers, LineChart } from "lucide-react";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { formatDateTime, formatNumber } from "../../lib/format";
import type { Language } from "../strategies/types";
import { Controls } from "./Controls";
import { Decisions } from "./Decisions";
import { EmergencyStop } from "./EmergencyStop";
import { LiveGate } from "./LiveGate";
import { useInstanceStream } from "./useInstanceStream";
import type {
  InstanceDecision,
  InstanceDetail as InstanceDetailRecord,
  InstanceState,
  LiveEligibility,
  PaperClient,
  PaperStatus,
} from "./types";

type LoadState = "loading" | "error" | "ready";

const STATUS_TONE: Record<PaperStatus, "positive" | "warning" | "neutral"> = {
  running: "positive",
  paused: "warning",
  stopped: "neutral",
};

interface PaperDetailProps {
  client: PaperClient;
  token: string;
  instanceId: string;
}

export function PaperDetail({ client, token, instanceId }: PaperDetailProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [state, setState] = useState<LoadState>("loading");
  const [detail, setDetail] = useState<InstanceDetailRecord | null>(null);
  const [events, setEvents] = useState<InstanceDecision[]>([]);
  const [eligibility, setEligibility] = useState<LiveEligibility | null>(null);
  const [gateBusy, setGateBusy] = useState(false);
  const [gateError, setGateError] = useState(false);
  const [override, setOverride] = useState<{ status: PaperStatus; at: string } | null>(null);
  const [reload, setReload] = useState(0);
  const stream = useInstanceStream(token, instanceId);

  useEffect(() => {
    let active = true;
    Promise.all([
      client.get(token, instanceId),
      client.events(token, instanceId, language),
      client.eligibility(token, instanceId),
    ])
      .then(([instance, log, gate]) => {
        if (active) {
          setDetail(instance);
          setEvents(log.items);
          setEligibility(gate);
          setState("ready");
        }
      })
      .catch(() => {
        if (active) {
          setState("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, instanceId, language, reload, token]);

  if (state === "loading") {
    return <StateView state="loading" title={t("paper.loading")} />;
  }
  if (state === "error" || detail === null) {
    return (
      <StateView
        state="error"
        title={t("paper.errorTitle")}
        description={t("paper.errorBody")}
        actionLabel={t("paper.retry")}
        onAction={() => setReload((value) => value + 1)}
      />
    );
  }

  const update = stream.update;
  const streamStatus = update?.paper_status ?? detail.paper_status;
  const status =
    override !== null && (update === null || update.as_of < override.at)
      ? override.status
      : streamStatus;
  const equity = update?.equity ?? detail.virtual_balance;
  const balance = update?.balance ?? detail.virtual_balance;
  const positions = update?.positions ?? [];
  const decisions = update?.decisions.length ? update.decisions : events;
  const money = (value: string) => formatNumber(Number(value), language);

  const changed = (next: InstanceState) => {
    setOverride({ status: next.paper_status, at: new Date().toISOString() });
    setDetail((current) =>
      current === null
        ? current
        : {
            ...current,
            status: next.status,
            paper_status: next.paper_status,
            virtual_balance: next.virtual_balance,
            paper_started_at: next.paper_started_at,
          },
    );
  };

  const acceptChecklist = async () => {
    if (eligibility === null) {
      return;
    }
    setGateBusy(true);
    setGateError(false);
    try {
      setEligibility(await client.acceptChecklist(token, detail.id, eligibility.checklist_version));
    } catch {
      setGateError(true);
    } finally {
      setGateBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
        onClick={() => navigate("/strategies")}
      >
        {t("paper.back")}
      </Button>

      <Button
        fullWidth
        variant="secondary"
        onClick={() => navigate(`/instances/${detail.id}/version`)}
      >
        {t("versioning.open")}
      </Button>

      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="truncate text-title text-ink-1">{detail.name}</h1>
            <p className="mt-1 text-caption text-ink-3">
              {detail.strategy_key} · v{detail.version}
            </p>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-2">
            <Badge tone="warning" dot>
              {t("paper.badge")}
            </Badge>
            <Badge tone={STATUS_TONE[status]}>{t(`paper.status.${status}`)}</Badge>
          </div>
        </div>

        <div className="mt-5 rounded-card bg-surface-2 p-4">
          <p className="text-caption text-ink-3">{t("paper.equity")}</p>
          <p className="mt-1 text-number-hero text-ink-1" dir="ltr">
            {money(equity)} USD
          </p>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-caption text-ink-3">
            <span>
              {t("paper.balance")}: <span dir="ltr">{money(balance)}</span>
            </span>
            <span>{t("paper.virtual", { value: money(detail.virtual_balance) })}</span>
          </div>
          {update && (
            <p className="mt-1 text-caption text-ink-3">
              {t("paper.asOf", { value: formatDateTime(new Date(update.as_of), language) })}
            </p>
          )}
        </div>

        <dl className="mt-4 grid grid-cols-3 gap-2">
          <Meta icon={<Layers size={16} aria-hidden />} label={t("paper.symbols")}>
            {detail.symbols.join(", ")}
          </Meta>
          <Meta icon={<Gauge size={16} aria-hidden />} label={t("paper.timeframe")}>
            {detail.timeframe}
          </Meta>
          <Meta icon={<LineChart size={16} aria-hidden />} label={t("paper.positions")}>
            {String(positions.length)}
          </Meta>
        </dl>
      </Card>

      <Banner tone="info" title={t("paper.simulatedTitle")}>
        {t("paper.simulatedBody")}
      </Banner>

      {stream.status === "reconnecting" && update === null && (
        <Banner tone="warning" title={t("paper.streamOffline")}>
          {t("paper.streamOfflineBody")}
        </Banner>
      )}

      <Controls
        client={client}
        token={token}
        instance={{ id: detail.id, paper_status: status }}
        onChanged={changed}
      />

      <EmergencyStop client={client} token={token} instanceId={detail.id} onChanged={changed} />

      {eligibility !== null && (
        <LiveGate
          eligibility={eligibility}
          language={language}
          busy={gateBusy}
          error={gateError}
          onAccept={() => void acceptChecklist()}
        />
      )}

      <Card className="space-y-2">
        <h2 className="text-headline text-ink-1">{t("paper.openPositions")}</h2>
        {positions.length === 0 ? (
          <p className="py-4 text-center text-body text-ink-3">{t("paper.noPositions")}</p>
        ) : (
          positions.map((position) => (
            <ListRow
              key={`${position.symbol}-${position.open_time}`}
              title={position.symbol}
              subtitle={t("paper.openedAt", {
                value: formatDateTime(new Date(position.open_time), language),
              })}
              leading={
                <Badge tone={position.side === "buy" ? "positive" : "negative"}>
                  {t(`paper.side.${position.side}`)}
                </Badge>
              }
              trailing={
                <span className="text-body text-ink-1" dir="ltr">
                  {position.volume} @ {position.open_price}
                </span>
              }
            />
          ))
        )}
      </Card>

      <Decisions decisions={decisions} language={language} />
    </div>
  );
}

function Meta({ icon, label, children }: { icon: ReactNode; label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="flex items-center gap-1 text-caption text-ink-3">
        {icon}
        <span className="truncate">{label}</span>
      </dt>
      <dd className="mt-1 truncate text-caption font-medium text-ink-1">{children}</dd>
    </div>
  );
}
