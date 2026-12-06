import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../../lib/api";
import i18n from "../../../lib/i18n";
import { BacktestResult } from "./BacktestResult";
import { makeClient, RESULT } from "./fixtures";
import type { ResultClient } from "./types";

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
      trades: vi.fn(async () => ({ items: [], total: 0, next_cursor: null })),
      candles: vi.fn(async () => ({
        run_id: "run-123",
        symbol: "EURUSD",
        timeframe: "M15",
        candles: [],
        total_points: 0,
        stride: 1,
        downsampled: false,
      })),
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
      trades: vi.fn(async () => ({ items: [], total: 0, next_cursor: null })),
      candles: vi.fn(async () => ({
        run_id: "run-123",
        symbol: "EURUSD",
        timeframe: "M15",
        candles: [],
        total_points: 0,
        stride: 1,
        downsampled: false,
      })),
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
