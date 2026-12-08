import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { ApiError } from "../../../lib/api";
import i18n from "../../../lib/i18n";
import { AdminStrategiesScreen } from "./AdminStrategiesScreen";
import type { AdminStrategiesClient, AdminStrategy } from "./types";

const STRATEGY: AdminStrategy = {
  id: "strategy-1",
  key: "smart",
  name: "Smart",
  description: "EMA crossover.",
  status: "active",
  versions: [
    {
      id: "version-2",
      version: "1.1.0",
      status: "draft",
      published_at: null,
      changelog_en: "Faster EMA.",
      changelog_fa: "EMA سریع‌تر.",
      adoption: 0,
      deprecated_at: null,
      force_stopped_at: null,
    },
    {
      id: "version-1",
      version: "1.0.0",
      status: "published",
      published_at: "2026-12-01T00:00:00Z",
      changelog_en: "Initial.",
      changelog_fa: "اولیه.",
      adoption: 2,
      deprecated_at: null,
      force_stopped_at: null,
    },
  ],
};

function makeClient(overrides: Partial<AdminStrategiesClient> = {}): AdminStrategiesClient {
  return {
    list: vi.fn(async () => ({ items: [STRATEGY] })),
    publish: vi.fn(async () => ({ changed: true })),
    updateChangelog: vi.fn(async () => ({})),
    deprecate: vi.fn(async () => ({})),
    forceStop: vi.fn(async () => ({ stopped: 2 })),
    ...overrides,
  };
}

function renderScreen(client: AdminStrategiesClient) {
  return render(
    <MemoryRouter>
      <AdminStrategiesScreen client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("AdminStrategiesScreen", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("lists versions with adoption and publishes a draft after confirmation", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);

    expect(await screen.findByText("smart")).toBeInTheDocument();
    expect(screen.getByText("2 instances")).toBeInTheDocument();
    expect(screen.getByText("Draft")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Publish" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Publish v1.1.0?")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Run checks and publish" }));

    await waitFor(() => expect(client.publish).toHaveBeenCalledWith("token", "version-2"));
    expect(await screen.findByText("v1.1.0 published.")).toBeInTheDocument();
  });

  it("requires both languages for deprecation and sends the messages", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);
    await screen.findByText("smart");

    await user.click(screen.getByRole("button", { name: "Deprecate" }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Deprecate version" }));
    expect(within(dialog).getByText("Both languages are required")).toBeInTheDocument();

    await user.type(within(dialog).getByLabelText("English warning"), "Old version.");
    await user.type(within(dialog).getByLabelText("Persian warning"), "نسخه قدیمی.");
    await user.click(within(dialog).getByRole("button", { name: "Deprecate version" }));

    await waitFor(() =>
      expect(client.deprecate).toHaveBeenCalledWith("token", "version-1", {
        message_en: "Old version.",
        message_fa: "نسخه قدیمی.",
      }),
    );
  });

  it("force-stops with a confirmation and shows forbidden for non-admins", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);
    await screen.findByText("smart");

    await user.click(screen.getByRole("button", { name: "Force stop" }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Force-stop version" }));
    await waitFor(() => expect(client.forceStop).toHaveBeenCalledWith("token", "version-1"));
    expect(await screen.findByText(/2 instances paused/)).toBeInTheDocument();

    const forbidden = makeClient({
      list: vi.fn(async () => {
        throw new ApiError(403, "forbidden", "Admin access required");
      }),
    });
    renderScreen(forbidden);
    expect(await screen.findByText("Admin access required")).toBeInTheDocument();
  });
});
