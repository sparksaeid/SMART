/** Live backtest status with WebSocket progress, resume and reconnect. */

import { useCallback, useEffect, useState } from "react";

import { ApiError } from "../../lib/api";
import type { BacktestStatus, RunStatus, RunningBacktestClient } from "./types";

const TERMINAL: ReadonlySet<RunStatus> = new Set(["done", "failed", "canceled"]);
const MAX_PREVIEW_POINTS = 120;

export interface RunProgress {
  load: "loading" | "ready" | "error" | "missing";
  status: BacktestStatus | null;
  progress: number;
  simulatedAt: string | null;
  equity: number[];
  previewStartedAt: number | null;
  reconnecting: boolean;
  canceling: boolean;
  cancelFailed: boolean;
  retry: () => void;
  cancel: () => Promise<void>;
}

export function useRunProgress(
  client: RunningBacktestClient,
  token: string,
  runId: string,
): RunProgress {
  const [load, setLoad] = useState<RunProgress["load"]>("loading");
  const [status, setStatus] = useState<BacktestStatus | null>(null);
  const [progress, setProgress] = useState(0);
  const [simulatedAt, setSimulatedAt] = useState<string | null>(null);
  const [equity, setEquity] = useState<number[]>([]);
  const [reconnecting, setReconnecting] = useState(false);
  const [canceling, setCanceling] = useState(false);
  const [cancelFailed, setCancelFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const [previewStartedAt, setPreviewStartedAt] = useState<number | null>(null);

  useEffect(() => {
    let disposed = false;
    let terminalSeen = false;
    let close: (() => void) | null = null;
    let timer: number | null = null;

    const applyStatus = (next: BacktestStatus) => {
      setStatus(next);
      setProgress((current) => Math.max(current, next.progress, next.status === "done" ? 100 : 0));
      if (next.simulated_at) {
        setSimulatedAt(next.simulated_at);
      }
      if (TERMINAL.has(next.status)) {
        terminalSeen = true;
      }
    };

    const connect = () => {
      if (disposed || terminalSeen) {
        return;
      }
      close = client.subscribe(token, runId, {
        onOpen: () => {
          if (!disposed) {
            setReconnecting(false);
          }
        },
        onMessage: (message) => {
          if (disposed || message.type === "heartbeat") {
            return;
          }
          if (typeof message.progress === "number") {
            setPreviewStartedAt((current) => current ?? Date.now());
            setProgress((current) => Math.max(current, message.progress ?? 0));
          }
          if (typeof message.simulated_at === "string") {
            setSimulatedAt(message.simulated_at);
          }
          if (typeof message.equity === "string") {
            const value = Number(message.equity);
            if (Number.isFinite(value)) {
              setEquity((current) => [...current.slice(-(MAX_PREVIEW_POINTS - 1)), value]);
            }
          }
          if (message.status === "running") {
            setStatus((current) =>
              current && current.status !== "running" ? { ...current, status: "running" } : current,
            );
          }
          if (message.status && TERMINAL.has(message.status as RunStatus)) {
            terminalSeen = true;
            setStatus((current) =>
              current ? { ...current, status: message.status as RunStatus } : current,
            );
            setProgress(100);
            close?.();
          }
        },
        onClose: () => {
          if (disposed || terminalSeen) {
            return;
          }
          setReconnecting(true);
          timer = window.setTimeout(async () => {
            try {
              const next = await client.status(token, runId);
              if (disposed) {
                return;
              }
              applyStatus(next);
              setReconnecting(false);
              if (!terminalSeen) {
                connect();
              }
            } catch {
              if (!disposed) {
                timer = window.setTimeout(connect, 4000);
              }
            }
          }, 1500);
        },
      });
    };

    client
      .status(token, runId)
      .then((next) => {
        if (disposed) {
          return;
        }
        applyStatus(next);
        setLoad("ready");
        if (!terminalSeen) {
          connect();
        }
      })
      .catch((error: unknown) => {
        if (disposed) {
          return;
        }
        setLoad(error instanceof ApiError && error.status === 404 ? "missing" : "error");
      });

    return () => {
      disposed = true;
      close?.();
      if (timer !== null) {
        window.clearTimeout(timer);
      }
    };
  }, [client, reload, runId, token]);

  const retry = useCallback(() => {
    setLoad("loading");
    setReconnecting(false);
    setPreviewStartedAt(null);
    setReload((current) => current + 1);
  }, []);

  const cancel = useCallback(async () => {
    setCanceling(true);
    setCancelFailed(false);
    try {
      const result = await client.cancel(token, runId);
      if (!result.accepted) {
        const next = await client.status(token, runId);
        setStatus(next);
        setProgress((current) => Math.max(current, next.progress));
      }
    } catch {
      setCancelFailed(true);
    } finally {
      setCanceling(false);
    }
  }, [client, runId, token]);

  return {
    load,
    status,
    progress,
    simulatedAt,
    equity,
    previewStartedAt,
    reconnecting,
    canceling,
    cancelFailed,
    retry,
    cancel,
  };
}
