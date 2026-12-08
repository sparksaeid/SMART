import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../../lib/api";
import i18n from "../../../lib/i18n";
import { AdminDataScreen } from "./AdminDataScreen";
import type { AdminDataClient, CoverageMap, QualityReport } from "./types";

const COVERAGE: CoverageMap = {
  generated_at: "2026-12-08T12:00:00Z",
  items: [
    {
      broker: "paper",
      symbol: "EURUSD",
      timeframe: "M15",
      ranges: [{ start: "2026-01-01T00:00:00Z", end: "2026-02-01T00:00:00Z" }],
      rows: 100,
      quality_flags: [],
      data_version: "sha256:test",
      last_sync: "2026-12-08T11:00:00Z",
    },
  ],
};

const QUALITY: QualityReport = {
  symbol: "EURUSD",
  timeframe: "M15",
  start: "2026-01-01T00:00:00Z",
  end: "2026-02-01T00:00:00Z",
  rows: 3,
  ok: true,
  issues: [],
  data_version: "sha256:test",
};

function makeClient(overrides: Partial<AdminDataClient> = {}): AdminDataClient {
  return {
    coverage: vi.fn(async () => COVERAGE),
    quality: vi.fn(async () => QUALITY),
    resync: vi.fn(async () => ({
      symbol: "EURUSD",
      timeframe: "M15",
      written: 3,
      total_rows: 3,
      data_version: "sha256:test",
      quality_flags: [],
    })),
    importCsv: vi.fn(async () => ({
      symbol: "EURUSD",
      timeframe: "M15",
      rows: 2,
      start: "2026-01-01T10:00:00Z",
      end: "2026-01-01T10:15:00Z",
      provenance: "imports/paper/EURUSD-M15.json",
    })),
    ...overrides,
  };
}

function renderScreen(client: AdminDataClient) {
  return render(
    <MemoryRouter>
      <AdminDataScreen client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("AdminDataScreen", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("renders coverage and runs quality and re-sync", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    expect(await screen.findByText("Coverage map")).toBeInTheDocument();
    expect(screen.getByText("EURUSD")).toBeInTheDocument();
    expect(screen.getByText("100")).toBeInTheDocument();
    expect(screen.getByText("Clean")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Check quality" }));
    await waitFor(() => expect(client.quality).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("3 candles, no quality issues.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Re-sync now" }));
    await waitFor(() => expect(client.resync).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("3 new candles written; 3 total.")).toBeInTheDocument();
  });

  it("imports CSV and shows forbidden for non-admins", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);
    await screen.findByText("Coverage map");

    await user.type(
      screen.getByLabelText("CSV content"),
      "open_time,open,high,low,close,tick_volume,spread",
    );
    await user.click(screen.getByRole("button", { name: "Import CSV" }));
    await waitFor(() => expect(client.importCsv).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("2 candles imported.")).toBeInTheDocument();

    renderScreen(
      makeClient({
        coverage: vi.fn(async () => {
          throw new ApiError(403, "forbidden", "Admin access required");
        }),
      }),
    );
    expect(await screen.findByText("Admin access required")).toBeInTheDocument();
  });
});
