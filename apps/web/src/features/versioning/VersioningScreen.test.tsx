import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, useLocation } from "react-router-dom";

import { ApiError } from "../../lib/api";
import i18n from "../../lib/i18n";
import type { BacktestStatus, RunningBacktestClient } from "../backtest/types";
import { VersioningScreen } from "./VersioningScreen";
import type { UpdateCard, VersioningClient } from "./types";

const UPDATE: UpdateCard = {
  available: true,
  breaking: false,
  current_version: "1.0.0",
  latest_version: "1.1.0",
  latest_version_id: "version-2",
  changelog_en: "Faster EMA and new threshold.",
  changelog_fa: "EMA سریع‌تر و آستانه جدید.",
  changes: [
    { key: "threshold", kind: "added", old_key: null, old: null, new: 0.5 },
    { key: "fast", kind: "changed", old_key: "old_fast", old: 10, new: 12 },
    { key: "legacy", kind: "removed", old_key: "legacy", old: "x", new: null },
  ],
  reason: "compatible",
};

function makeClient(overrides: Partial<VersioningClient> = {}): VersioningClient {
  return {
    update: vi.fn(async () => UPDATE),
    history: vi.fn(async () => ({ items: [] })),
    upgrade: vi.fn(async () => ({})),
    rollback: vi.fn(async () => ({})),
    compareVersions: vi.fn(async () => ({
      current_run_id: "run-1",
      candidate_run_id: "run-2",
      current_cached: false,
      candidate_cached: false,
    })),
    ...overrides,
  };
}

function status(runId: string, state: BacktestStatus["status"] = "done"): BacktestStatus {
  return {
    id: runId,
    status: state,
    progress: state === "done" ? 100 : 10,
    simulated_at: null,
    summary: null,
    error: null,
    data_version: "sha256:test",
    created_at: "2026-12-08T12:00:00Z",
    started_at: null,
    finished_at: null,
  };
}

function makeStatusClient(state: BacktestStatus["status"] = "done"): RunningBacktestClient {
  return {
    status: vi.fn(async (_token: string, runId: string) => status(runId, state)),
    cancel: vi.fn(async (runId: string) => ({
      run_id: runId,
      status: "canceled",
      accepted: true,
    })),
    subscribe: vi.fn(() => () => undefined),
  };
}

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="location">{`${location.pathname}${location.search}`}</span>;
}

function renderScreen(
  client: VersioningClient,
  statusClient: RunningBacktestClient = makeStatusClient(),
) {
  return render(
    <MemoryRouter>
      <VersioningScreen
        client={client}
        token="token"
        instanceId="instance-1"
        statusClient={statusClient}
      />
      <LocationProbe />
    </MemoryRouter>,
  );
}

describe("VersioningScreen", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows the changelog and added/removed/changed diff", async () => {
    renderScreen(makeClient());

    expect(await screen.findByText("Update available")).toBeInTheDocument();
    expect(screen.getByText("Faster EMA and new threshold.")).toBeInTheDocument();
    expect(screen.getByText("threshold")).toBeInTheDocument();
    expect(screen.getByText("Added")).toBeInTheDocument();
    expect(screen.getByText("Removed")).toBeInTheDocument();
    expect(screen.getByText("Changed")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upgrade to v1.1.0" })).toBeEnabled();
  });

  it("confirms upgrade and rollback and calls the API", async () => {
    const user = userEvent.setup();
    const client = makeClient({
      history: vi.fn(async () => ({
        items: [
          {
            action: "upgrade",
            from_version: "1.0.0",
            to_version: "1.1.0",
            from_params: {},
            to_params: {},
            created_at: "2026-12-08T12:00:00Z",
          },
        ],
      })),
    });
    renderScreen(client);
    await screen.findByText("Update available");

    await user.click(screen.getByRole("button", { name: "Upgrade to v1.1.0" }));
    const upgradeDialog = screen.getByRole("dialog");
    await user.click(within(upgradeDialog).getByRole("button", { name: "Upgrade now" }));
    await waitFor(() =>
      expect(client.upgrade).toHaveBeenCalledWith("token", "instance-1", "version-2"),
    );

    await user.click(await screen.findByRole("button", { name: "Roll back" }));
    const rollbackDialog = screen.getByRole("dialog");
    await user.click(within(rollbackDialog).getByRole("button", { name: "Roll back now" }));
    await waitFor(() => expect(client.rollback).toHaveBeenCalledWith("token", "instance-1"));
  });

  it("keeps a breaking update unavailable and renders in Persian", async () => {
    renderScreen(
      makeClient({ update: vi.fn(async () => ({ ...UPDATE, available: false, breaking: true })) }),
    );
    expect(await screen.findByText("Breaking")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upgrade to v1.1.0" })).toBeDisabled();

    await i18n.changeLanguage("fa");
    renderScreen(makeClient());
    expect(await screen.findByText("به‌روزرسانی موجود")).toBeInTheDocument();
    expect(screen.getAllByText("سازگار").length).toBeGreaterThanOrEqual(1);
  });

  it("asks for a period when no prior run exists, then opens compare", async () => {
    const user = userEvent.setup();
    const compareVersions = vi
      .fn<VersioningClient["compareVersions"]>()
      .mockRejectedValueOnce(
        new ApiError(409, "conflict", "no_previous_run", { reason: "no_previous_run" }),
      )
      .mockResolvedValueOnce({
        current_run_id: "run-1",
        candidate_run_id: "run-2",
        current_cached: false,
        candidate_cached: false,
      });
    renderScreen(makeClient({ compareVersions }));

    await screen.findByText("Update available");
    await user.click(screen.getByRole("button", { name: "Backtest both" }));
    expect(await screen.findByText("Choose a backtest period")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Run both versions" }));

    await waitFor(() => expect(compareVersions).toHaveBeenCalledTimes(2));
    expect(compareVersions.mock.calls[1][2]).toEqual({
      start: expect.any(String),
      end: expect.any(String),
    });
    await waitFor(() =>
      expect(screen.getByTestId("location").textContent).toBe(
        "/backtest/compare?first=run-1&second=run-2",
      ),
    );
  });
});
