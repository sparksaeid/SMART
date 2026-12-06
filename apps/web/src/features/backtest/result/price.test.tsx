import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../../lib/i18n";
import { makeClient, TRADES } from "./fixtures";
import { PriceSection } from "./PriceSection";

function renderPrice(client = makeClient(), language: "en" | "fa" = "en") {
  return render(
    <MemoryRouter>
      <PriceSection client={client} token="token" runId="run-123" language={language} />
    </MemoryRouter>,
  );
}

describe("PriceSection", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("draws the close line and entry/exit markers from the trade prices", async () => {
    const client = makeClient();
    client.trades = vi.fn(async () => ({
      items: TRADES.slice(0, 2),
      total: 2,
      next_cursor: null,
    }));
    renderPrice(client);

    expect(
      await screen.findByRole("img", { name: "Price chart with trade markers" }),
    ).toBeInTheDocument();
    expect(screen.getAllByTestId("trade-marker")).toHaveLength(4);
    expect(screen.getByText("Showing 300 of 600 candles (stride 20).")).toBeInTheDocument();
    expect(screen.getByText(/Triangles mark entries/)).toBeInTheDocument();
  });

  it("renders the designed empty state when no candles are stored", async () => {
    const client = makeClient();
    client.candles = vi.fn(async () => ({
      run_id: "run-123",
      symbol: "EURUSD",
      timeframe: "M15",
      candles: [],
      total_points: 0,
      stride: 1,
      downsampled: false,
    }));
    renderPrice(client);

    expect(await screen.findByText("No candles were stored for this run.")).toBeInTheDocument();
  });

  it("renders the Persian price copy", async () => {
    await i18n.changeLanguage("fa");
    try {
      renderPrice(undefined, "fa");
      expect(await screen.findByText("قیمت و معاملات")).toBeInTheDocument();
      expect(screen.getByText(/مثلث‌ها ورود/)).toBeInTheDocument();
    } finally {
      await i18n.changeLanguage("en");
    }
  });
});
