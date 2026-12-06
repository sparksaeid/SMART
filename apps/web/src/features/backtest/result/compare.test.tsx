import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../../lib/i18n";
import type { BacktestStatus } from "../types";
import { Compare } from "./Compare";
import type { CompareClient } from "./compareClient";
import { RESULT } from "./fixtures";
import type { CompareResponseDto, MetricDeltaDto } from "./types";

const A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const QUEUED = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";

function run(id: string, net: string, status: BacktestStatus["status"] = "done"): BacktestStatus {
  return {
    id,
    status,
    progress: status === "done" ? 100 : 0,
    simulated_at: null,
    summary: status === "done" ? { net_profit: net } : null,
    error: null,
    data_version: null,
    created_at: "2026-12-01T00:00:00Z",
    started_at: null,
    finished_at: null,
  };
}

function delta(first: string, second: string, change: string): MetricDeltaDto {
  return { first, second, delta: change };
}

const COMPARE: CompareResponseDto = {
  runs: [
    { run_id: A, symbol: "EURUSD", timeframe: "M15" },
    { run_id: B, symbol: "EURUSD", timeframe: "H1" },
  ],
  deltas: {
    net_profit: delta("100.5", "40", "-60.5"),
    return_pct: delta("1.005", "0.4", "-0.605"),
    max_drawdown_pct: delta("2.5", "1.25", "-1.25"),
    sharpe: delta("1.1", "0.8", "-0.3"),
    sortino: delta("1.6", "1.1", "-0.5"),
    profit_factor: { first: "1.8", second: null, delta: null },
    win_rate: delta("55", "50", "-5"),
    expectancy: delta("5.025", "2", "-3.025"),
    trade_count: delta("20", "10", "-10"),
  },
};

function makeClient(compare = vi.fn<CompareClient["compare"]>(async () => COMPARE)): CompareClient {
  return {
    listRuns: vi.fn(async () => ({
      items: [run(A, "100.5"), run(B, "40"), run(QUEUED, "0", "queued")],
      next_cursor: null,
    })),
    compare,
    result: vi.fn(async (_token, runId) => ({ ...RESULT, run_id: runId })),
  };
}

function renderCompare(client: CompareClient) {
  return render(
    <MemoryRouter initialEntries={["/backtest/compare"]}>
      <Compare client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("Compare", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("selects exactly two finished runs and shows the overlay and deltas", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderCompare(client);
    await screen.findByRole("heading", { name: "Compare runs" });

    expect(screen.queryByText(/#cccccccc/)).not.toBeInTheDocument();
    const compareButton = screen.getByRole("button", { name: "Compare runs" });
    expect(compareButton).toBeDisabled();

    await user.click(screen.getByRole("button", { name: /#aaaaaaaa/ }));
    expect(compareButton).toBeDisabled();
    await user.click(screen.getByRole("button", { name: /#bbbbbbbb/ }));
    expect(compareButton).toBeEnabled();
    await user.click(compareButton);

    await waitFor(() => expect(client.compare).toHaveBeenCalledWith("token", [A, B]));
    expect(await screen.findByText("Metric deltas")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Normalized equity comparison" })).toBeInTheDocument();
    expect(screen.getByText("100.5 USD")).toBeInTheDocument();
    expect(screen.getByText("40 USD")).toBeInTheDocument();
    expect(screen.getByText("-60.5 USD")).toBeInTheDocument();
    expect(screen.getByText("Net profit")).toBeInTheDocument();
    expect(screen.getByText("-5%")).toBeInTheDocument();
  });

  it("shows a retryable error when compare fails", async () => {
    const user = userEvent.setup();
    const client = makeClient(
      vi.fn<CompareClient["compare"]>(async () => {
        throw new Error("boom");
      }),
    );
    renderCompare(client);
    await screen.findByRole("heading", { name: "Compare runs" });

    await user.click(screen.getByRole("button", { name: /#aaaaaaaa/ }));
    await user.click(screen.getByRole("button", { name: /#bbbbbbbb/ }));
    await user.click(screen.getByRole("button", { name: "Compare runs" }));

    expect(await screen.findByText("Could not compare these runs")).toBeInTheDocument();
  });

  it("renders the Persian compare copy", async () => {
    await i18n.changeLanguage("fa");
    try {
      renderCompare(makeClient());
      expect(await screen.findByRole("heading", { name: "مقایسهٔ اجراها" })).toBeInTheDocument();
      expect(screen.getByText("اجراهای تمام‌شده")).toBeInTheDocument();
    } finally {
      await i18n.changeLanguage("en");
    }
  });
});
