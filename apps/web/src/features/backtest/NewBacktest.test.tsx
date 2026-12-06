import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../lib/api";
import i18n from "../../lib/i18n";
import type { StrategyInstance } from "../strategies/types";
import { NewBacktest } from "./NewBacktest";
import type { BacktestClient, BacktestSubmitResult } from "./types";

const INSTANCE: StrategyInstance = {
  id: "instance-1",
  name: "Smart 1.0.0",
  strategy_key: "smart",
  version: "1.0.0",
  params: { fast_ema: 20 },
  symbols: ["EURUSD", "GBPUSD"],
  timeframe: "M15",
  status: "draft",
  created_at: "2026-12-06T12:00:00Z",
};

const RESULT: BacktestSubmitResult = {
  run_id: "run-123",
  status: "queued",
  cached: false,
  cache_key: "sha256:" + "a".repeat(64),
  summary: null,
};

function makeClient(overrides: Partial<BacktestClient> = {}): BacktestClient {
  return {
    listInstances: vi.fn(async () => ({ items: [INSTANCE] })),
    submit: vi.fn(async () => RESULT),
    ...overrides,
  };
}

function renderScreen(client: BacktestClient) {
  return render(
    <MemoryRouter>
      <NewBacktest client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("NewBacktest", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("submits one symbol with the chosen period and shows the queued run", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    expect(await screen.findByText("New backtest")).toBeInTheDocument();
    expect(screen.getByText("Platform paper feed")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Strategy instance"), INSTANCE.id);
    await user.click(screen.getByRole("button", { name: "3M" }));
    await user.click(screen.getByRole("button", { name: "Run backtest" }));

    await waitFor(() => expect(client.submit).toHaveBeenCalledTimes(1));
    const [token, payload] = vi.mocked(client.submit).mock.calls[0];
    expect(token).toBe("token");
    expect(payload.instance_id).toBe(INSTANCE.id);
    expect(payload.symbols).toEqual(["EURUSD"]);
    expect(payload.timeframe).toBe("M15");
    expect(payload.initial_balance).toBe(10000);
    expect(payload.leverage).toBe(100);
    expect(payload.risk_percent).toBe(1);
    expect(payload.start).toMatch(/T00:00:00Z$/);
    expect(payload.end).toMatch(/T23:59:59Z$/);
    expect(payload.idempotency_key.length).toBeGreaterThan(0);

    expect(await screen.findByText("Backtest queued")).toBeInTheDocument();
    expect(screen.getByText("run-123")).toBeInTheDocument();
    expect(screen.getByText("Queued")).toBeInTheDocument();
  });

  it("explains a coverage failure with the available range", async () => {
    const user = userEvent.setup();
    const client = makeClient({
      submit: vi.fn(async () => {
        throw new ApiError(422, "validation_error", "outside", {
          reason: "insufficient_coverage",
          available_from: "2026-01-01T00:00:00Z",
          available_to: "2026-02-01T00:00:00Z",
        });
      }),
    });
    renderScreen(client);

    await screen.findByText("New backtest");
    await user.selectOptions(screen.getByLabelText("Strategy instance"), INSTANCE.id);
    await user.click(screen.getByRole("button", { name: "Run backtest" }));

    expect(await screen.findByText("Period outside available data")).toBeInTheDocument();
    expect(screen.getByText(/1 Jan 2026/)).toBeInTheDocument();
    expect(screen.getByText(/1 Feb 2026/)).toBeInTheDocument();
    expect(screen.queryByText("Backtest queued")).not.toBeInTheDocument();
  });

  it("blocks an invalid custom range and a missing instance", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    await screen.findByText("New backtest");
    await user.click(screen.getByRole("button", { name: "Run backtest" }));
    expect(await screen.findByText("Choose a strategy instance.")).toBeInTheDocument();
    expect(client.submit).not.toHaveBeenCalled();

    await user.selectOptions(screen.getByLabelText("Strategy instance"), INSTANCE.id);
    await user.click(screen.getByRole("button", { name: "Custom" }));
    fireEvent.change(screen.getByLabelText("Start date"), {
      target: { value: "2026-12-31" },
    });
    fireEvent.change(screen.getByLabelText("End date"), {
      target: { value: "2026-12-01" },
    });
    await user.click(screen.getByRole("button", { name: "Run backtest" }));

    expect(
      await screen.findByText("The end date must be after the start date."),
    ).toBeInTheDocument();
    expect(client.submit).not.toHaveBeenCalled();
  });

  it("renders the form copy in Persian for RTL", async () => {
    await i18n.changeLanguage("fa");
    document.documentElement.dir = "rtl";
    try {
      renderScreen(makeClient());
      expect(await screen.findByText("بک‌تست جدید")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "اجرای بک‌تست" })).toBeInTheDocument();
      expect(screen.getByLabelText("نمونهٔ استراتژی")).toBeInTheDocument();
    } finally {
      document.documentElement.dir = "ltr";
      await i18n.changeLanguage("en");
    }
  });

  it("shows the designed empty state when there is no instance", async () => {
    const client = makeClient({ listInstances: vi.fn(async () => ({ items: [] })) });
    renderScreen(client);

    expect(await screen.findByText("No strategy instances yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open strategies" })).toBeInTheDocument();
  });
});
