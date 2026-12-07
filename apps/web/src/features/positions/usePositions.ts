/** Live account/positions WebSocket with heartbeat and bounded reconnect. */

import { useEffect, useState } from "react";

import type { AccountUpdate, StreamStatus } from "./types";

const PING_INTERVAL_MS = 15_000;
const MAX_RETRY_MS = 15_000;

interface PositionsState {
  update: AccountUpdate | null;
  status: StreamStatus;
  unavailable: boolean;
}

export function usePositions(token: string | null, accountId: string | null): PositionsState {
  const [update, setUpdate] = useState<AccountUpdate | null>(null);
  const [status, setStatus] = useState<StreamStatus>(() =>
    token && accountId ? "connecting" : "idle",
  );
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    if (!token || !accountId) {
      return;
    }
    let closed = false;
    let attempt = 0;
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let pingTimer: number | undefined;

    const stopPing = () => {
      if (pingTimer !== undefined) {
        window.clearInterval(pingTimer);
        pingTimer = undefined;
      }
    };

    const connect = () => {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(
        `${protocol}//${window.location.host}/api/v1/ws/accounts/${accountId}?token=${encodeURIComponent(token)}`,
      );

      socket.onopen = () => {
        attempt = 0;
        setStatus("open");
        stopPing();
        pingTimer = window.setInterval(() => {
          if (socket?.readyState === WebSocket.OPEN) {
            socket.send("ping");
          }
        }, PING_INTERVAL_MS);
      };

      socket.onmessage = (event) => {
        try {
          const message = JSON.parse(String(event.data)) as { type?: string };
          if (message.type === "account") {
            setUpdate(message as AccountUpdate);
            setUnavailable(false);
          } else if (message.type === "unavailable") {
            setUnavailable(true);
          }
        } catch {
          // Malformed frames are ignored; the next valid frame updates the screen.
        }
      };

      socket.onerror = () => {
        socket?.close();
      };

      socket.onclose = () => {
        stopPing();
        if (closed) {
          return;
        }
        setStatus("reconnecting");
        const delay = Math.min(1000 * 2 ** attempt, MAX_RETRY_MS);
        attempt += 1;
        retryTimer = window.setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      closed = true;
      stopPing();
      if (retryTimer !== undefined) {
        window.clearTimeout(retryTimer);
      }
      socket?.close();
    };
  }, [accountId, token]);

  return { update, status, unavailable };
}
