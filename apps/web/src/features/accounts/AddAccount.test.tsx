import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../lib/api";
import i18n from "../../lib/i18n";
import { AddAccount } from "./AddAccount";
import type { AccountClient, AccountRecord, AccountValidation } from "./types";

const VALIDATION: AccountValidation = {
  broker: "aron",
  server: "AronMarkets-Demo",
  login_masked: "••••5678",
  currency: "USD",
  balance: "1000.00",
  equity: "1001.50",
  margin_used: "100.00",
  free_margin: "901.50",
  leverage: 100,
  trade_allowed: false,
};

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
    validate: vi.fn(async () => VALIDATION),
    create: vi.fn(async () => ACCOUNT),
    list: vi.fn(async () => ({ items: [ACCOUNT] })),
    get: vi.fn(async () => ({ ...ACCOUNT, snapshot: null })),
    delete: vi.fn(),
    ...overrides,
  };
}

function renderScreen(client: AccountClient) {
  return render(
    <MemoryRouter>
      <AddAccount client={client} token="token" />
    </MemoryRouter>,
  );
}

async function fillCredentials(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Server"), "AronMarkets-Demo");
  await user.type(screen.getByLabelText("Account number"), "12345678");
  await user.type(screen.getByLabelText("Investor password"), "investor-secret");
}

describe("AddAccount", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("validates, reviews and saves the account", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    await fillCredentials(user);
    await user.click(screen.getByRole("button", { name: "Verify connection" }));

    expect(await screen.findByText("Connection verified")).toBeInTheDocument();
    expect(screen.getByText("••••5678")).toBeInTheDocument();
    expect(screen.getByText("1,000")).toBeInTheDocument();
    expect(screen.getByText("1:100")).toBeInTheDocument();
    expect(client.validate).toHaveBeenCalledWith("token", {
      broker: "aron",
      server: "AronMarkets-Demo",
      login: 12345678,
      password: "investor-secret",
    });

    await user.click(screen.getByRole("button", { name: "Save account" }));

    expect(await screen.findByText("Account connected")).toBeInTheDocument();
    expect(client.create).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "View positions" })).toBeInTheDocument();
  });

  it("shows friendly validation messages and does not call the API", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    await user.click(screen.getByRole("button", { name: "Verify connection" }));

    expect(await screen.findByText("Enter the server name.")).toBeInTheDocument();
    expect(screen.getByText("Enter a valid account number.")).toBeInTheDocument();
    expect(screen.getByText("Enter the investor password.")).toBeInTheDocument();
    expect(client.validate).not.toHaveBeenCalled();
  });

  it("shows the auth error and keeps the account unsaved", async () => {
    const user = userEvent.setup();
    const client = makeClient({
      validate: vi.fn(async () => {
        throw new ApiError(422, "broker_auth", "The server rejected the login or password.");
      }),
    });
    renderScreen(client);

    await fillCredentials(user);
    await user.click(screen.getByRole("button", { name: "Verify connection" }));

    expect(await screen.findByText("Login failed")).toBeInTheDocument();
    expect(
      screen.getByText("Check the server, account number and investor password."),
    ).toBeInTheDocument();
    expect(client.create).not.toHaveBeenCalled();
    expect(screen.queryByText("Connection verified")).not.toBeInTheDocument();
  });

  it("maps a broker timeout to a retryable message", async () => {
    const user = userEvent.setup();
    const client = makeClient({
      validate: vi.fn(async () => {
        throw new ApiError(504, "broker_timeout", "The broker did not respond in time.");
      }),
    });
    renderScreen(client);

    await fillCredentials(user);
    await user.click(screen.getByRole("button", { name: "Verify connection" }));

    expect(await screen.findByText("The broker did not respond")).toBeInTheDocument();
    await waitFor(() => expect(client.validate).toHaveBeenCalledTimes(1));
  });
});
