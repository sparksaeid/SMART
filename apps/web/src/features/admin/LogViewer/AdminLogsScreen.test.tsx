import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../../lib/api";
import i18n from "../../../lib/i18n";
import { AdminLogsScreen } from "./AdminLogsScreen";
import type { AdminLogsClient, AuditPage, LogPage } from "./types";

const LOGS: LogPage = {
  items: [
    {
      timestamp: "2026-12-08T12:00:00Z",
      level: "INFO",
      event: "login_attempt",
      request_id: "req-1",
      user_id: "user-1",
      data: { note: "visible" },
    },
    {
      timestamp: "2026-12-08T11:00:00Z",
      level: "ERROR",
      event: "backtest_failed",
      request_id: "req-2",
      user_id: "user-2",
      data: {},
    },
  ],
  total: 2,
  limit: 50,
  offset: 0,
};

const AUDIT: AuditPage = {
  items: [
    {
      id: "audit-1",
      actor_id: "admin-1",
      action: "version.deprecated",
      entity: "strategy_version",
      entity_id: "version-1",
      diff: { message_en: "Old." },
      request_id: "req-1",
      ip: "127.0.0.1",
      created_at: "2026-12-08T12:00:00Z",
    },
  ],
  total: 1,
  limit: 50,
  offset: 0,
};

function makeClient(overrides: Partial<AdminLogsClient> = {}): AdminLogsClient {
  return {
    logs: vi.fn(async () => LOGS),
    audit: vi.fn(async () => AUDIT),
    ...overrides,
  };
}

function renderScreen(client: AdminLogsClient) {
  return render(
    <MemoryRouter>
      <AdminLogsScreen client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("AdminLogsScreen", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows logs, applies filters and switches to audit", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    expect(await screen.findByText("login_attempt")).toBeInTheDocument();
    expect(screen.getByText("req-1")).toBeInTheDocument();
    expect(screen.getByText("2 entries")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Request id"), "req-2");
    await user.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() =>
      expect(client.logs).toHaveBeenLastCalledWith(
        "token",
        expect.objectContaining({ request_id: "req-2", limit: 50, offset: 0 }),
      ),
    );

    await user.click(screen.getByRole("tab", { name: "Audit" }));
    expect(await screen.findByText("version.deprecated")).toBeInTheDocument();
    expect(screen.getByText("1 entries")).toBeInTheDocument();
    await waitFor(() => expect(client.audit).toHaveBeenCalled());
  });

  it("shows forbidden for non-admins", async () => {
    renderScreen(
      makeClient({
        logs: vi.fn(async () => {
          throw new ApiError(403, "forbidden", "Admin access required");
        }),
      }),
    );
    expect(await screen.findByText("Admin access required")).toBeInTheDocument();
  });
});
