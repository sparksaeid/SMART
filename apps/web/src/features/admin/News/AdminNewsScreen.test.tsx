import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../../lib/api";
import i18n from "../../../lib/i18n";
import { AdminNewsScreen } from "./AdminNewsScreen";
import type { AdminNewsClient, AdminNewsHealth } from "./types";

const HEALTH: AdminNewsHealth = {
  status: "degraded",
  provider: "forex_factory",
  event_count: 0,
  last_attempt_at: null,
  last_success_at: null,
  last_error: "feed unavailable",
  stale_after_minutes: 120,
};

function makeClient(overrides: Partial<AdminNewsClient> = {}): AdminNewsClient {
  return {
    health: vi.fn(async () => HEALTH),
    sync: vi.fn(async () => ({
      status: "healthy",
      inserted: 2,
      updated: 0,
      unchanged: 0,
      event_count: 2,
      last_success_at: "2026-12-08T12:00:00Z",
      error: null,
    })),
    importCsv: vi.fn(async () => ({
      inserted: 2,
      updated: 0,
      unchanged: 0,
      rows: 2,
    })),
    ...overrides,
  };
}

function renderScreen(client: AdminNewsClient) {
  return render(
    <MemoryRouter>
      <AdminNewsScreen client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("AdminNewsScreen", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows provider health and runs a manual sync", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    expect(await screen.findByText("Provider health")).toBeInTheDocument();
    expect(screen.getByText("Degraded")).toBeInTheDocument();
    expect(screen.getByText("feed unavailable")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Sync now" }));
    await waitFor(() => expect(client.sync).toHaveBeenCalledWith("token"));
    expect(await screen.findByText(/2 inserted, 0 updated, 0 unchanged/)).toBeInTheDocument();
  });

  it("imports CSV and shows forbidden for non-admins", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);
    await screen.findByText("Provider health");

    await user.type(screen.getByLabelText("CSV content"), "time,currency,impact,title");
    await user.click(screen.getByRole("button", { name: "Import CSV" }));
    await waitFor(() => expect(client.importCsv).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("2 rows read; 2 new events.")).toBeInTheDocument();

    renderScreen(
      makeClient({
        health: vi.fn(async () => {
          throw new ApiError(403, "forbidden", "Admin access required");
        }),
      }),
    );
    expect(await screen.findByText("Admin access required")).toBeInTheDocument();
  });
});
