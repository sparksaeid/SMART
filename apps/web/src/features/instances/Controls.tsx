/** Start/pause/stop controls with an explicit confirmation sheet. */

import { Pause, Play, Square } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import type { InstanceState, PaperAction, PaperClient, PaperStatus } from "./types";

interface ControlsProps {
  client: PaperClient;
  token: string;
  instance: { id: string; paper_status: PaperStatus };
  onChanged: (state: InstanceState) => void;
}

const ORDER: Record<PaperStatus, PaperAction[]> = {
  running: ["pause", "stop"],
  paused: ["start", "stop"],
  stopped: ["start"],
};

export function Controls({ client, token, instance, onChanged }: ControlsProps) {
  const { t } = useTranslation();
  const [pending, setPending] = useState<PaperAction | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (pending === null) {
      return;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) {
        setPending(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, pending]);

  const run = async (action: PaperAction) => {
    setBusy(true);
    setFailed(false);
    try {
      onChanged(await client.control(token, instance.id, action));
      setPending(null);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="space-y-3">
      <h2 className="text-headline text-ink-1">{t("paper.controls")}</h2>
      {failed && (
        <Banner tone="negative" title={t("paper.actionError")}>
          {t("paper.actionErrorBody")}
        </Banner>
      )}
      <div className="flex flex-wrap gap-2">
        {ORDER[instance.paper_status].map((action) => (
          <Button
            key={action}
            variant={action === "stop" ? "danger" : action === "start" ? "primary" : "secondary"}
            leadingIcon={icon(action)}
            disabled={busy}
            onClick={() => setPending(action)}
          >
            {label(action, instance.paper_status, t)}
          </Button>
        ))}
      </div>

      {pending !== null && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4"
          role="presentation"
          onClick={() => {
            if (!busy) {
              setPending(null);
            }
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="paper-confirm-title"
            className="w-full max-w-[430px] rounded-card border border-line bg-surface-1 p-5 shadow-xl"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="paper-confirm-title" className="text-headline font-semibold text-ink-1">
              {t(`paper.confirm.${pending}.title`)}
            </h2>
            <p className="mt-2 text-body text-ink-2">{t(`paper.confirm.${pending}.body`)}</p>
            <Button
              className="mt-4"
              fullWidth
              variant={pending === "stop" ? "danger" : "primary"}
              disabled={busy}
              onClick={() => void run(pending)}
            >
              {busy ? t("paper.working") : t(`paper.confirm.${pending}.action`)}
            </Button>
            <Button
              className="mt-2"
              fullWidth
              variant="ghost"
              disabled={busy}
              onClick={() => setPending(null)}
            >
              {t("paper.cancel")}
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}

function label(action: PaperAction, status: PaperStatus, t: (key: string) => string): string {
  if (action === "start" && status === "paused") {
    return t("paper.resume");
  }
  return t(`paper.actions.${action}`);
}

function icon(action: PaperAction) {
  if (action === "start") {
    return <Play size={16} aria-hidden />;
  }
  if (action === "pause") {
    return <Pause size={16} aria-hidden />;
  }
  return <Square size={16} aria-hidden />;
}
