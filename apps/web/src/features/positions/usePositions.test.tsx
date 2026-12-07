import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { usePositions } from "./usePositions";
import type { AccountUpdate } from "./types";

const UPDATE: AccountUpdate = {
  type: "account",
  balance: "1000.00",
  equity: "1001.50",
  margin_used: "100.00",
  free_margin: "901.50",
  floating_pnl: "1.50",
  currency: "USD",
  leverage: 100,
  trade_allowed: false,
  positions: [
    {
      position_id: "47572437",
      symbol: "EURUSD",
      side: "buy",
      volume: "0.01",
      open_price: "1.08299",
      current_price: "1.08310",
      stop_loss: null,
      take_profit: "1.09",
      floating_pnl: "0.11",
      opened_at: "2026-12-07T08:34:00Z",
    },
  ],
  as_of: "2026-12-07T09:00:00Z",
};

class FakeSocket {
  static OPEN = 1;
  static CLOSED = 3;
  static instances: FakeSocket[] = [];

  readyState = 0;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(readonly url: string) {
    FakeSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = FakeSocket.CLOSED;
    this.onclose?.();
  }

  open() {
    this.readyState = FakeSocket.OPEN;
    this.onopen?.();
  }
}

describe("usePositions", () => {
  beforeEach(() => {
    FakeSocket.instances = [];
    vi.useFakeTimers();
    vi.stubGlobal("WebSocket", FakeSocket);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("streams account updates, pings and reconnects with backoff", () => {
    const { result } = renderHook(() => usePositions("token", "account-1"));

    expect(result.current.status).toBe("connecting");
    const first = FakeSocket.instances[0];
    expect(first.url).toContain("/api/v1/ws/accounts/account-1?token=token");

    act(() => first.open());
    expect(result.current.status).toBe("open");

    act(() => {
      first.onmessage?.({ data: JSON.stringify(UPDATE) } as MessageEvent);
    });
    expect(result.current.update?.positions[0].symbol).toBe("EURUSD");
    expect(result.current.update?.equity).toBe("1001.50");

    act(() => {
      vi.advanceTimersByTime(15_000);
    });
    expect(first.sent).toContain("ping");

    act(() => first.close());
    expect(result.current.status).toBe("reconnecting");

    act(() => {
      vi.advanceTimersByTime(1_000);
    });
    expect(FakeSocket.instances).toHaveLength(2);
    act(() => FakeSocket.instances[1].open());
    expect(result.current.status).toBe("open");
  });

  it("marks the stream unavailable without dropping the socket", () => {
    const { result } = renderHook(() => usePositions("token", "account-1"));
    const socket = FakeSocket.instances[0];
    act(() => socket.open());
    act(() => {
      socket.onmessage?.({ data: JSON.stringify({ type: "unavailable" }) } as MessageEvent);
    });

    expect(result.current.unavailable).toBe(true);
    expect(result.current.status).toBe("open");
  });

  it("closes the socket on unmount", () => {
    const { unmount } = renderHook(() => usePositions("token", "account-1"));
    const socket = FakeSocket.instances[0];
    unmount();

    expect(socket.readyState).toBe(FakeSocket.CLOSED);
  });
});
