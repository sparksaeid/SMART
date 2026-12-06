import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../lib/i18n";
import { RunningBacktest } from "./RunningBacktest";
import type {
  BacktestStatus,
  ProgressHandlers,
  ProgressMessage,
  RunningBacktestClient,
} from "./types";

function status(overrides: Partial<BacktestStatus> = {}): BacktestStatus {
  return {
    id: "run-123",
    status: "queued",
    progress: 0,
    simulated_at: null,
    summary: null,
    error: null,
    data_version: "sha256:" + "a".repeat(64),
    created_at: "2026-12-06T12:00:00Z",
    started_at: null,
    finished_at: null,
    ...overrides,
  };
}

class FakeClient implements RunningBacktestClient {
  handlers: ProgressHandlers | null = null;
  subscriptions = 0;
  status = vi.fn<RunningBacktestClient["status"]>(async () => status());
  cancel = vi.fn<RunningBacktestClient["cancel"]>(async () => ({
    run_id: "run-123",
    status: "running",
    accepted: true,
  }));

  subscribe = vi.fn((_token: string, _runId: string, handlers: ProgressHandlers) => {
    this.handlers = handlers;
    this.subscriptions += 1;
    return () => {
      this.handlers = null;
    };
  });

  emit(message: ProgressMessage) {
    this.handlers?.onMessage(message);
  }

  drop() {
    this.handlers?.onClose?.();
  }
}

function renderRun(client: FakeClient) {
  return render(
    <MemoryRouter>
      <RunningBacktest client={client} token="token" runId="run-123" />
    </MemoryRouter>,
  );
}

describe("RunningBacktest", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows the queued state and subscribes for progress", async () => {
    const client = new FakeClient();
    renderRun(client);

    expect(await screen.findByText("Backtest queued")).toBeInTheDocument();
    expect(screen.getByText("Waiting for a worker to pick up this run.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeInTheDocument();
    await waitFor(() => expect(client.subscribe).toHaveBeenCalledTimes(1));
  });

  it("renders live progress, simulated date and the equity preview", async () => {
    const client = new FakeClient();
    renderRun(client);
    await screen.findByText("Backtest queued");

    act(() => {
      client.emit({
        status: "running",
        progress: 42,
        simulated_at: "2025-01-05T12:00:00Z",
        equity: "1012.5",
      });
    });

    expect(await screen.findByText("42%")).toBeInTheDocument();
    expect(screen.getByText(/Jan 5, 2025/)).toBeInTheDocument();
    expect(screen.getByText(/1,012.5 USD/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Equity preview" })).toBeInTheDocument();
  });

  it("resumes a running run from the REST status", async () => {
    const client = new FakeClient();
    client.status.mockResolvedValueOnce(
      status({ status: "running", progress: 60, started_at: "2026-12-06T12:00:05Z" }),
    );
    renderRun(client);

    expect(await screen.findByText("60%")).toBeInTheDocument();
    expect(screen.getByText("Backtest running")).toBeInTheDocument();
    await waitFor(() => expect(client.subscribe).toHaveBeenCalledTimes(1));
  });

  it("shows the finished summary when the run is done", async () => {
    const client = new FakeClient();
    client.status.mockResolvedValueOnce(
      status({
        status: "done",
        progress: 100,
        summary: { net_profit: "12.75", trade_count: 15 },
      }),
    );
    renderRun(client);

    expect(await screen.findByText("Backtest finished")).toBeInTheDocument();
    expect(screen.getByText(/\+12.75 USD/)).toBeInTheDocument();
    expect(screen.getByText("15")).toBeInTheDocument();
    expect(client.subscribe).not.toHaveBeenCalled();
  });

  it("confirms a cancel and reflects the canceled event", async () => {
    const user = userEvent.setup();
    const client = new FakeClient();
    client.status.mockResolvedValueOnce(status({ status: "running", progress: 25 }));
    renderRun(client);
    await screen.findByText("25%");

    await user.click(screen.getByRole("button", { name: "Cancel run" }));
    expect(screen.getByText("Cancel this backtest?")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancel run" }));

    await waitFor(() => expect(client.cancel).toHaveBeenCalledWith("token", "run-123"));
    act(() => client.emit({ status: "canceled" }));

    expect(await screen.findByText("Backtest canceled")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel run" })).not.toBeInTheDocument();
  });

  it("shows a reconnect banner when the socket drops", async () => {
    const client = new FakeClient();
    client.status.mockResolvedValueOnce(status({ status: "running", progress: 10 }));
    renderRun(client);
    await screen.findByText("10%");

    act(() => client.drop());

    expect(screen.getByText("Connection lost. Reconnecting…")).toBeInTheDocument();
  });

  it("renders the run copy in Persian", async () => {
    await i18n.changeLanguage("fa");
    const client = new FakeClient();
    client.status.mockResolvedValueOnce(status({ status: "running", progress: 15 }));
    try {
      renderRun(client);
      expect(await screen.findByText("بک‌تست در حال اجراست")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "لغو اجرا" })).toBeInTheDocument();
    } finally {
      await i18n.changeLanguage("en");
    }
  });
});
