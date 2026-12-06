import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../../lib/api";
import i18n from "../../../lib/i18n";
import { BacktestResult } from "./BacktestResult";
import type { BacktestResultDto, ResultClient } from "./types";

const RESULT: BacktestResultDto = {
  run_id: "run-123",
  status: "done",
  schema_version: 1,
  summary: {
    initial_balance: "10000",
    final_equity: "10133.77",
    net_profit: "133.77",
    return_pct: "1.3377",
    max_drawdown: "50",
    max_drawdown_pct: "0.5",
    sharpe: "1.2",
    sortino: "1.8",
    profit_factor: "1.6",
    expectancy: "8.918",
    win_rate: "53.3333",
    avg_win: "20",
    avg_loss: "-12",
    trade_count: 15,
    avg_holding_minutes: "90",
    exposure: "0.42",
    monthly: { "2025-02": "93.77", "2025-01": "40" },
    r_distribution: { "1..2": 4, "2..3": 3 },
    long: { trades: 8, wins: 5, net_pnl: "90", win_rate: "62.5" },
    short: { trades: 7, wins: 3, net_pnl: "43.77", win_rate: "42.86" },
    weekdays: {},
    sessions: {},
    final_balance: "10100",
    symbol: "EURUSD",
    timeframe: "M15",
    bars: 600,
  },
  data_version: "sha256:" + "c".repeat(64),
  equity: {
    points: [
      { time: "2025-01-01T00:00:00Z", equity: "10000" },
      { time: "2025-01-10T00:00:00Z", equity: "10050" },
      { time: "2025-02-01T00:00:00Z", equity: "10133.77" },
    ],
    total_points: 1200,
    stride: 4,
    downsampled: true,
  },
  trades_total: 15,
  finished_at: "2026-12-06T12:00:00Z",
};

function makeClient(result = RESULT): ResultClient {
  return { result: vi.fn(async () => result) };
}

function renderResult(client: ResultClient) {
  return render(
    <MemoryRouter>
      <BacktestResult client={client} token="token" runId="run-123" />
    </MemoryRouter>,
  );
}

describe("BacktestResult overview", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("renders the hero, KPIs, chart and monthly heatmap from the API", async () => {
    renderResult(makeClient());

    expect(await screen.findByText("+133.77 USD")).toBeInTheDocument();
    expect(screen.getByText("Return +1.34%")).toBeInTheDocument();
    expect(screen.getByText("10,133.77 USD")).toBeInTheDocument();
    expect(screen.getByText("10,000 USD")).toBeInTheDocument();
    expect(screen.getByText("-0.5%")).toBeInTheDocument();
    expect(screen.getByText("-50 USD")).toBeInTheDocument();
    expect(screen.getByText("53.33%")).toBeInTheDocument();
    expect(screen.getByText("15")).toBeInTheDocument();
    expect(screen.getByText("1h 30m")).toBeInTheDocument();
    expect(screen.getByText("42%")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Equity and drawdown chart" })).toBeInTheDocument();
    expect(screen.getByText("Showing 3 of 1,200 points (stride 4).")).toBeInTheDocument();
    expect(screen.getByText("Jan 2025")).toBeInTheDocument();
    expect(screen.getByText("Feb 2025")).toBeInTheDocument();
    expect(screen.getByText("+40")).toBeInTheDocument();
    expect(screen.getByText("+93.77")).toBeInTheDocument();
    expect(screen.getByText(/Data version sha256:c/)).toBeInTheDocument();
  });

  it("offers a retry when the result cannot load", async () => {
    const user = userEvent.setup();
    const client: ResultClient = {
      result: vi
        .fn<ResultClient["result"]>()
        .mockRejectedValueOnce(new ApiError(500, "internal_error", "boom"))
        .mockResolvedValueOnce(RESULT),
    };
    renderResult(client);

    expect(await screen.findByText("Could not load this result")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Try again" }));

    await waitFor(() => expect(client.result).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("+133.77 USD")).toBeInTheDocument();
  });

  it("shows the not-found state for a foreign run", async () => {
    const client: ResultClient = {
      result: vi.fn(async () => {
        throw new ApiError(404, "not_found", "missing");
      }),
    };
    renderResult(client);

    expect(await screen.findByText("Backtest not found")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New backtest" })).toBeInTheDocument();
  });

  it("renders the result labels in Persian", async () => {
    await i18n.changeLanguage("fa");
    try {
      renderResult(makeClient());
      expect(await screen.findByText("سود خالص")).toBeInTheDocument();
      expect(screen.getByText("سرمایهٔ پایانی")).toBeInTheDocument();
      expect(screen.getByText("حداکثر افت")).toBeInTheDocument();
    } finally {
      await i18n.changeLanguage("en");
    }
  });
});
