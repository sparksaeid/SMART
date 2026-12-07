import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../lib/i18n";
import { HistoryScreen } from "./HistoryScreen";
import type { Deal, HistoryClient } from "./types";

const DEAL_1: Deal = {
  deal_id: "d1",
  position_id: "p1",
  symbol: "EURUSD",
  side: "buy",
  volume: "0.10",
  price: "1.08310",
  profit: "10.00",
  commission: "-0.20",
  swap: "0",
  entry: "out",
  source: "smart",
  result: "win",
  closed_at: "2026-12-05T09:00:00Z",
};

const DEAL_2: Deal = {
  ...DEAL_1,
  deal_id: "d2",
  symbol: "GBPUSD",
  profit: "-5.00",
  result: "loss",
};
const DEAL_3: Deal = {
  ...DEAL_1,
  deal_id: "d3",
  symbol: "USDJPY",
  profit: "0",
  result: "breakeven",
};

class FakeObserver {
  observe = vi.fn();
  disconnect = vi.fn();
  constructor(readonly callback: IntersectionObserverCallback) {}
}

function makeClient(overrides: Partial<HistoryClient> = {}): HistoryClient {
  return {
    list: vi.fn(async () => ({ items: [DEAL_1, DEAL_2], next_cursor: "next" })),
    exportCsv: vi.fn(async () => new Blob(["deal_id"], { type: "text/csv" })),
    ...overrides,
  };
}

function renderScreen(client: HistoryClient) {
  return render(
    <MemoryRouter>
      <HistoryScreen client={client} token="token" accountId="account-1" />
    </MemoryRouter>,
  );
}

describe("HistoryScreen", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
    vi.stubGlobal("IntersectionObserver", FakeObserver);
    vi.stubGlobal("URL", {
      ...URL,
      createObjectURL: vi.fn(() => "blob:history"),
      revokeObjectURL: vi.fn(),
    });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("loads a page, appends the next page and shows results", async () => {
    const user = userEvent.setup();
    const client = makeClient({
      list: vi
        .fn()
        .mockResolvedValueOnce({ items: [DEAL_1, DEAL_2], next_cursor: "next" })
        .mockResolvedValueOnce({ items: [DEAL_3], next_cursor: null }),
    });
    renderScreen(client);

    expect(await screen.findByText("EURUSD · Buy")).toBeInTheDocument();
    expect(screen.getByText("GBPUSD · Buy")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Load more" }));
    expect(await screen.findByText("USDJPY · Buy")).toBeInTheDocument();
    expect(client.list).toHaveBeenLastCalledWith("token", "account-1", {
      start: expect.any(String),
      end: expect.any(String),
      cursor: "next",
    });
  });

  it("applies filters and exports the exact filter set", async () => {
    const user = userEvent.setup();
    const client = makeClient({
      list: vi
        .fn()
        .mockResolvedValueOnce({ items: [DEAL_1, DEAL_2], next_cursor: null })
        .mockResolvedValue({ items: [DEAL_2], next_cursor: null }),
    });
    renderScreen(client);
    await screen.findByText("EURUSD · Buy");

    await user.type(screen.getByLabelText("Symbol"), "gbpusd");
    await user.selectOptions(screen.getByLabelText("Side"), "sell");
    await user.selectOptions(screen.getByLabelText("Result"), "loss");
    await user.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() =>
      expect(client.list).toHaveBeenLastCalledWith("token", "account-1", {
        start: expect.any(String),
        end: expect.any(String),
        symbol: "GBPUSD",
        side: "sell",
        result: "loss",
      }),
    );

    await user.click(screen.getByRole("button", { name: "Export CSV" }));
    expect(client.exportCsv).toHaveBeenCalledWith("token", "account-1", {
      start: expect.any(String),
      end: expect.any(String),
      symbol: "GBPUSD",
      side: "sell",
      result: "loss",
    });
    expect(URL.createObjectURL).toHaveBeenCalled();
  });

  it("shows the empty state", async () => {
    const client = makeClient({
      list: vi.fn(async () => ({ items: [], next_cursor: null })),
    });
    renderScreen(client);

    expect(await screen.findByText("No deals in this range")).toBeInTheDocument();
  });
});
