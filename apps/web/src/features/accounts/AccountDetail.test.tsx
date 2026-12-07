import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../lib/i18n";
import { AccountDetail } from "./AccountDetail";
import type { AccountClient, AccountDetail as AccountDetailRecord } from "./types";

const DETAIL: AccountDetailRecord = {
  id: "account-1",
  broker: "aron",
  server: "AronMarkets-Demo",
  login_masked: "••••5678",
  access_level: "investor",
  mode: "monitor",
  status: "connected",
  last_sync_at: "2026-12-07T09:00:00Z",
  created_at: "2026-12-07T09:00:00Z",
  snapshot: {
    currency: "USD",
    balance: "1000.00",
    equity: "1001.50",
    margin_used: "100.00",
    free_margin: "901.50",
    leverage: 100,
    trade_allowed: false,
    as_of: "2026-12-07T09:00:00Z",
  },
};

function makeClient(overrides: Partial<AccountClient> = {}): AccountClient {
  return {
    validate: vi.fn(),
    create: vi.fn(),
    list: vi.fn(),
    get: vi.fn(async () => DETAIL),
    delete: vi.fn(),
    ...overrides,
  };
}

function renderScreen(client: AccountClient) {
  return render(
    <MemoryRouter>
      <AccountDetail client={client} token="token" accountId="account-1" />
    </MemoryRouter>,
  );
}

describe("AccountDetail", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows the latest balance and margin snapshot", async () => {
    const client = makeClient();
    renderScreen(client);

    expect(await screen.findByText("••••5678")).toBeInTheDocument();
    expect(screen.getByText("1,000 USD")).toBeInTheDocument();
    expect(screen.getByText("1,001.5")).toBeInTheDocument();
    expect(screen.getByText("1:100")).toBeInTheDocument();
    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(client.get).toHaveBeenCalledWith("token", "account-1");
  });

  it("shows the live-unavailable state when the snapshot is missing", async () => {
    const client = makeClient({
      get: vi.fn(async () => ({ ...DETAIL, snapshot: null })),
    });
    renderScreen(client);

    expect(await screen.findByText("Live data unavailable")).toBeInTheDocument();
    expect(screen.queryByText("1,000 USD")).not.toBeInTheDocument();
  });

  it("shows a retryable detail error", async () => {
    const client = makeClient({
      get: vi.fn(async () => {
        throw new Error("network");
      }),
    });
    renderScreen(client);

    expect(await screen.findByText("Could not load the account")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("confirms disconnect and calls the delete endpoint", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    await screen.findByText("••••5678");
    await user.click(screen.getByRole("button", { name: "Disconnect account" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("This cannot be undone")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Disconnect account" }));

    await waitFor(() => expect(client.delete).toHaveBeenCalledWith("token", "account-1"));
  });

  it("keeps the sheet open and shows an error when delete fails", async () => {
    const user = userEvent.setup();
    const client = makeClient({
      delete: vi.fn(async () => {
        throw new Error("network");
      }),
    });
    renderScreen(client);

    await screen.findByText("••••5678");
    await user.click(screen.getByRole("button", { name: "Disconnect account" }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Disconnect account" }));

    expect(await screen.findByText("Could not disconnect")).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
});
