import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../../lib/i18n";
import { BacktestResult } from "./BacktestResult";
import { makeClient, TRADES } from "./fixtures";
import type { ResultClient } from "./types";

function renderResult(client: ResultClient) {
  return render(
    <MemoryRouter>
      <BacktestResult client={client} token="token" runId="run-123" />
    </MemoryRouter>,
  );
}

describe("BacktestResult details", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("paginates trades with cursor pages", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    client.trades = vi.fn(async (_token, _runId, cursor = 0) =>
      cursor === 0
        ? { items: TRADES.slice(0, 2), total: 3, next_cursor: 2 }
        : { items: TRADES.slice(2), total: 3, next_cursor: null },
    );
    renderResult(client);
    await screen.findByText("+133.77 USD");

    await user.click(screen.getByRole("tab", { name: "Trades" }));
    expect(await screen.findByText(/Buy EURUSD/)).toBeInTheDocument();
    expect(screen.getByText("+10.5 USD")).toBeInTheDocument();
    expect(screen.getByText("-2 USD")).toBeInTheDocument();
    expect(screen.getByText("Showing 2 of 3 trades")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Load more" }));
    expect(await screen.findByText("Showing 3 of 3 trades")).toBeInTheDocument();
    expect(screen.getAllByText(/Buy EURUSD/)).toHaveLength(2);
    expect(client.trades).toHaveBeenLastCalledWith("token", "run-123", 2, 50);
  });

  it("shows long/short, weekday, session and R breakdowns", async () => {
    const user = userEvent.setup();
    renderResult(makeClient());
    await screen.findByText("+133.77 USD");

    await user.click(screen.getByRole("tab", { name: "Analysis" }));

    expect(screen.getByText("Long")).toBeInTheDocument();
    expect(screen.getByText("Short")).toBeInTheDocument();
    expect(screen.getByText("+90 USD")).toBeInTheDocument();
    expect(screen.getByText("+43.77 USD")).toBeInTheDocument();
    expect(screen.getByText("Monday")).toBeInTheDocument();
    expect(screen.getByText("London")).toBeInTheDocument();
    expect(screen.getByText("R-multiple distribution")).toBeInTheDocument();
    expect(screen.getByText("1..2")).toBeInTheDocument();
    expect(screen.getByText(">3")).toBeInTheDocument();
  });

  it("renders the trades and analysis labels in Persian", async () => {
    await i18n.changeLanguage("fa");
    try {
      renderResult(makeClient());
      await screen.findByText("سود خالص");
      const user = userEvent.setup();
      await user.click(screen.getByRole("tab", { name: "تحلیل" }));
      expect(screen.getByText("بر اساس روز هفته")).toBeInTheDocument();
      expect(screen.getByText("دوشنبه")).toBeInTheDocument();
    } finally {
      await i18n.changeLanguage("en");
    }
  });
});
