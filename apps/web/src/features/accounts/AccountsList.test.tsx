import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../lib/i18n";
import { AccountsList } from "./AccountsList";
import type { AccountClient, AccountRecord } from "./types";

const ACCOUNT: AccountRecord = {
  id: "account-1",
  broker: "aron",
  server: "AronMarkets-Demo",
  login_masked: "••••5678",
  access_level: "investor",
  mode: "monitor",
  status: "connected",
  last_sync_at: "2026-12-07T09:00:00Z",
  created_at: "2026-12-07T09:00:00Z",
};

function makeClient(overrides: Partial<AccountClient> = {}): AccountClient {
  return {
    validate: vi.fn(),
    create: vi.fn(),
    list: vi.fn(async () => ({ items: [ACCOUNT] })),
    get: vi.fn(),
    delete: vi.fn(),
    ...overrides,
  };
}

function renderScreen(client: AccountClient) {
  return render(
    <MemoryRouter>
      <AccountsList client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("AccountsList", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("lists accounts with status and last sync", async () => {
    const client = makeClient();
    renderScreen(client);

    expect(await screen.findByText("••••5678")).toBeInTheDocument();
    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(screen.getByText(/AronMarkets-Demo/)).toBeInTheDocument();
    expect(client.list).toHaveBeenCalledWith("token");
  });

  it("shows the empty state with an add action", async () => {
    const user = userEvent.setup();
    const client = makeClient({ list: vi.fn(async () => ({ items: [] })) });
    renderScreen(client);

    expect(await screen.findByText("No accounts yet")).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Add account" })[0]);
  });

  it("shows a retryable load error", async () => {
    const client = makeClient({
      list: vi.fn(async () => {
        throw new Error("network");
      }),
    });
    renderScreen(client);

    expect(await screen.findByText("Could not load accounts")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
