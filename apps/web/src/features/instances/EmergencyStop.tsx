/** Always-reachable hold-to-confirm emergency stop. */

import { OctagonAlert } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { useFocusTrap } from "../../design/useFocusTrap";
import type { EmergencyMode, InstanceState, PaperClient } from "./types";

const HOLD_MS = 1200;

interface EmergencyStopProps {
  client: PaperClient;
  token: string;
  instanceId: string;
  onChanged: (state: InstanceState) => void;
}

export function EmergencyStop({ client, token, instanceId, onChanged }: EmergencyStopProps) {
  const { t } = useTranslation();
  const [held, setHeld] = useState(0);
  const [armed, setArmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  const started = useRef(0);
  const dialogRef = useRef<HTMLDivElement>(null);

  useFocusTrap(
    armed,
    dialogRef,
    busy
      ? undefined
      : () => {
          setArmed(false);
          setHeld(0);
        },
  );

  const clear = () => {
    if (timer.current !== undefined) {
      window.clearInterval(timer.current);
      timer.current = undefined;
    }
  };

  useEffect(() => clear, []);

  const start = () => {
    if (busy || armed) {
      return;
    }
    clear();
    started.current = Date.now();
    setHeld(0);
    timer.current = window.setInterval(() => {
      const progress = Math.min(1, (Date.now() - started.current) / HOLD_MS);
      setHeld(progress);
      if (progress >= 1) {
        clear();
        setArmed(true);
      }
    }, 40);
  };

  const cancel = () => {
    if (armed) {
      return;
    }
    clear();
    setHeld(0);
  };

  const run = async (mode: EmergencyMode) => {
    setBusy(true);
    setFailed(false);
    try {
      const next = await client.emergencyStop(token, instanceId, mode, HOLD_MS);
      onChanged(next);
      setArmed(false);
      setHeld(0);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="space-y-3 border-negative/50">
      <div className="flex items-start gap-2">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-negative-soft text-negative">
          <OctagonAlert size={18} aria-hidden />
        </span>
        <div>
          <h2 className="text-headline text-ink-1">{t("paper.emergency.title")}</h2>
          <p className="mt-0.5 text-caption text-ink-3">{t("paper.emergency.body")}</p>
        </div>
      </div>

      <Button
        fullWidth
        variant="danger"
        disabled={busy || armed}
        onPointerDown={start}
        onPointerUp={cancel}
        onPointerLeave={cancel}
        onPointerCancel={cancel}
        onKeyDown={(event) => {
          if ((event.key === " " || event.key === "Enter") && !event.repeat) {
            start();
          }
        }}
        onKeyUp={cancel}
      >
        {held > 0
          ? t("paper.emergency.holding", { percent: Math.round(held * 100) })
          : t("paper.emergency.hold")}
      </Button>
      <div
        role="progressbar"
        aria-label={t("paper.emergency.title")}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(held * 100)}
        className="h-1.5 overflow-hidden rounded-full bg-surface-3"
      >
        <div
          className="h-full bg-negative transition-[width] duration-75"
          style={{ width: `${held * 100}%` }}
        />
      </div>

      {failed && (
        <Banner tone="negative" title={t("paper.actionError")}>
          {t("paper.actionErrorBody")}
        </Banner>
      )}

      {armed && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-4"
          role="presentation"
        >
          <div
            ref={dialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="emergency-title"
            tabIndex={-1}
            className="w-full max-w-[430px] rounded-card border border-negative/40 bg-surface-1 p-5 shadow-xl"
          >
            <h2 id="emergency-title" className="text-headline font-semibold text-ink-1">
              {t("paper.emergency.confirmTitle")}
            </h2>
            <p className="mt-2 text-body text-ink-2">{t("paper.emergency.confirmBody")}</p>
            <Button
              className="mt-4"
              fullWidth
              variant="danger"
              disabled={busy}
              onClick={() => void run("flatten")}
            >
              {t("paper.emergency.flatten")}
            </Button>
            <Button
              className="mt-2"
              fullWidth
              variant="secondary"
              disabled={busy}
              onClick={() => void run("pause")}
            >
              {t("paper.emergency.pauseOnly")}
            </Button>
            <Button
              className="mt-2"
              fullWidth
              variant="ghost"
              disabled={busy}
              onClick={() => {
                setArmed(false);
                setHeld(0);
              }}
            >
              {t("paper.cancel")}
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
