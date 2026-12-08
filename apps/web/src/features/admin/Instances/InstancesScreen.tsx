/** Admin instance filtering, forced state and emergency controls. */

import { OctagonX, Pause, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { TextField } from "../../../design/primitives/TextField";
import { useFocusTrap } from "../../../design/useFocusTrap";
import { ApiError } from "../../../lib/api";
import type { AdminInstanceList, AdminInstancesClient, Maintenance } from "./types";

interface InstancesScreenProps {
  client: AdminInstancesClient;
  token: string;
}

export function InstancesScreen({ client, token }: InstancesScreenProps) {
  const { t } = useTranslation();
  const [load, setLoad] = useState<"loading" | "ready" | "error" | "forbidden">("loading");
  const [list, setList] = useState<AdminInstanceList | null>(null);
  const [maintenance, setMaintenance] = useState<Maintenance | null>(null);
  const [mode, setMode] = useState("");
  const [status, setStatus] = useState("");
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [confirmation, setConfirmation] = useState("");
  const [reason, setReason] = useState("admin action");
  const confirmRef = useRef<HTMLDivElement>(null);

  useFocusTrap(confirming, confirmRef, busy ? undefined : () => setConfirming(false));

  useEffect(() => {
    let active = true;
    Promise.all([client.list(token, mode, status), client.maintenance(token)])
      .then(([instances, state]) => {
        if (active) {
          setList(instances);
          setMaintenance(state);
          setLoad("ready");
        }
      })
      .catch((error) => {
        if (active) {
          setLoad(error instanceof ApiError && error.status === 403 ? "forbidden" : "error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, mode, reload, status, token]);

  const refresh = async () => {
    const instances = await client.list(token, mode, status);
    setList(instances);
    setMaintenance(await client.maintenance(token));
  };

  const force = async (action: "pause" | "stop", instanceId: string) => {
    setBusy(true);
    setFailed(false);
    try {
      if (action === "pause") {
        await client.pause(token, instanceId, reason);
        setNotice(t("admin.instances.paused"));
      } else {
        await client.stop(token, instanceId, reason);
        setNotice(t("admin.instances.stopped"));
      }
      await refresh();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const globalStop = async () => {
    setBusy(true);
    setFailed(false);
    try {
      const result = await client.globalStop(token, confirmation);
      setNotice(t("admin.instances.globalDone", { count: result.stopped }));
      setConfirming(false);
      setConfirmation("");
      await refresh();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const toggleMaintenance = async () => {
    if (maintenance === null) {
      return;
    }
    setBusy(true);
    setFailed(false);
    try {
      const next = await client.setMaintenance(token, !maintenance.enabled);
      setMaintenance(next);
      setNotice(
        next.enabled ? t("admin.instances.maintenanceOn") : t("admin.instances.maintenanceOff"),
      );
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  if (load === "loading") {
    return <StateView state="loading" title={t("admin.instances.loading")} />;
  }
  if (load === "forbidden") {
    return (
      <StateView
        state="forbidden"
        title={t("admin.instances.forbiddenTitle")}
        description={t("admin.instances.forbiddenBody")}
      />
    );
  }
  if (load === "error" || list === null) {
    return (
      <StateView
        state="error"
        title={t("admin.instances.errorTitle")}
        description={t("admin.instances.errorBody")}
        actionLabel={t("admin.instances.retry")}
        onAction={() => {
          setLoad("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("admin.instances.title")}</h1>
        <p className="text-body text-ink-2">{t("admin.instances.subtitle")}</p>
      </header>

      {notice && (
        <Banner tone="info" title={t("admin.instances.noticeTitle")}>
          {notice}
        </Banner>
      )}
      {failed && (
        <Banner tone="negative" title={t("admin.instances.actionError")}>
          {t("admin.instances.actionErrorBody")}
        </Banner>
      )}

      <Card className="flex flex-wrap items-end gap-2">
        <label className="space-y-2">
          <span className="block text-body font-medium text-ink-1">
            {t("admin.instances.mode")}
          </span>
          <select
            className="min-h-11 rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
            value={mode}
            onChange={(event) => setMode(event.target.value)}
          >
            <option value="">{t("admin.instances.allModes")}</option>
            <option value="paper">{t("admin.instances.paper")}</option>
            <option value="live">{t("admin.instances.live")}</option>
          </select>
        </label>
        <label className="space-y-2">
          <span className="block text-body font-medium text-ink-1">
            {t("admin.instances.status")}
          </span>
          <select
            className="min-h-11 rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option value="">{t("admin.instances.allStatuses")}</option>
            <option value="active">{t("admin.instances.active")}</option>
            <option value="draft">{t("admin.instances.draft")}</option>
            <option value="archived">{t("admin.instances.archived")}</option>
          </select>
        </label>
        <div className="min-w-48 flex-1">
          <TextField label={t("admin.instances.reason")} value={reason} onChange={setReason} />
        </div>
        <Button variant="secondary" disabled={busy} onClick={() => void toggleMaintenance()}>
          {maintenance?.enabled
            ? t("admin.instances.disableMaintenance")
            : t("admin.instances.enableMaintenance")}
        </Button>
        <Button
          variant="danger"
          leadingIcon={<OctagonX size={16} aria-hidden />}
          disabled={busy}
          onClick={() => setConfirming(true)}
        >
          {t("admin.instances.global")}
        </Button>
      </Card>

      <Card className="space-y-2">
        <p className="text-caption text-ink-3">
          {t("admin.instances.count", { total: list.total })}
        </p>
        {list.items.length === 0 ? (
          <p className="py-6 text-center text-body text-ink-3">{t("admin.instances.empty")}</p>
        ) : (
          list.items.map((instance) => (
            <div
              key={instance.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-card bg-surface-2 px-3 py-2"
            >
              <div>
                <p className="text-body font-medium text-ink-1">{instance.name}</p>
                <p className="text-caption text-ink-3" dir="ltr">
                  {instance.username ?? instance.telegram_id} · {instance.strategy_key} v
                  {instance.version} · {instance.mode}/{instance.paper_status}
                </p>
              </div>
              <div className="flex items-center gap-2">
                {instance.risk_pause_reason && (
                  <Badge tone="warning">{instance.risk_pause_reason}</Badge>
                )}
                <Button
                  size="sm"
                  variant="secondary"
                  leadingIcon={<Pause size={14} aria-hidden />}
                  disabled={busy}
                  onClick={() => void force("pause", instance.id)}
                >
                  {t("admin.instances.pause")}
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  leadingIcon={<Square size={14} aria-hidden />}
                  disabled={busy}
                  onClick={() => void force("stop", instance.id)}
                >
                  {t("admin.instances.stop")}
                </Button>
              </div>
            </div>
          ))
        )}
      </Card>

      {confirming && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="presentation"
          onClick={() => setConfirming(false)}
        >
          <div
            ref={confirmRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="global-stop-title"
            tabIndex={-1}
            className="w-full max-w-[460px] rounded-card border border-line bg-surface-1 p-5"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="global-stop-title" className="text-headline text-ink-1">
              {t("admin.instances.globalTitle")}
            </h2>
            <p className="mt-1 text-body text-ink-2">{t("admin.instances.globalBody")}</p>
            <div className="mt-3">
              <TextField
                label={t("admin.instances.confirmation")}
                value={confirmation}
                onChange={setConfirmation}
                dir="ltr"
                placeholder="STOP ALL"
              />
            </div>
            <Button
              className="mt-4"
              fullWidth
              variant="danger"
              disabled={busy || confirmation.trim().toUpperCase() !== "STOP ALL"}
              onClick={() => void globalStop()}
            >
              {t("admin.instances.globalAction")}
            </Button>
            <Button className="mt-2" fullWidth variant="ghost" onClick={() => setConfirming(false)}>
              {t("admin.instances.cancel")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
