/** Settings and account-data component tests. */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../lib/i18n";
import { TYPE_GROUPS } from "../notifications/catalog";
import type { NotificationType } from "../notifications/types";
import { AboutScreen } from "./AboutScreen";
import { SettingsScreen } from "./SettingsScreen";
import type { AppSettings, SettingsClient } from "./types";

const TYPES = TYPE_GROUPS.flatMap((group) => group.types);

function settings(overrides: Partial<AppSettings> = {}): AppSettings {
  return {
    language: "en",
    timezone: "UTC",
    theme: "auto",
    haptics_enabled: true,
    number_format: "locale",
    notifications: {
      types: Object.fromEntries(TYPES.map((type) => [type, true])) as Record<
        NotificationType,
        boolean
      >,
      quiet_hours_enabled: false,
      quiet_hours_start: null,
      quiet_hours_end: null,
    },
    ...overrides,
  };
}

function makeClient(overrides: Partial<SettingsClient> = {}) {
  const current = settings();
  return {
    get: vi.fn<SettingsClient["get"]>(async () => current),
    update: vi.fn<SettingsClient["update"]>(async (_token, patch) => ({
      ...current,
      ...patch,
    })),
    exportData: vi.fn<SettingsClient["exportData"]>(
      async () => new Blob(["{}"], { type: "application/json" }),
    ),
    deleteAccount: vi.fn<SettingsClient["deleteAccount"]>(async () => {}),
    about: vi.fn<SettingsClient["about"]>(async () => ({
      version: "1.0.0",
      docs_url: "https://example.com/docs",
      support_url: "https://t.me/example",
      legal: "Not financial advice.",
    })),
    ...overrides,
  };
}

function renderSettings(client: SettingsClient) {
  return render(
    <MemoryRouter>
      <SettingsScreen client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("settings", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    document.documentElement.dir = "ltr";
    await i18n.changeLanguage("en");
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: vi.fn(() => "blob:test"),
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: vi.fn(),
    });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("loads preferences and updates haptics, theme and number format", async () => {
    const client = makeClient();
    renderSettings(client);

    expect(await screen.findByRole("heading", { name: "Preferences" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("switch", { name: "Haptics" }));
    await waitFor(() =>
      expect(client.update).toHaveBeenCalledWith("token", { haptics_enabled: false }),
    );

    await userEvent.click(screen.getByRole("button", { name: "Dark" }));
    await waitFor(() => expect(client.update).toHaveBeenCalledWith("token", { theme: "dark" }));

    await userEvent.click(screen.getByRole("button", { name: "Latin digits" }));
    await waitFor(() =>
      expect(client.update).toHaveBeenCalledWith("token", { number_format: "latin" }),
    );
  });

  it("updates the timezone and language", async () => {
    const client = makeClient();
    renderSettings(client);

    const timezone = await screen.findByLabelText("Timezone");
    await userEvent.selectOptions(timezone, "Asia/Tehran");
    await waitFor(() =>
      expect(client.update).toHaveBeenCalledWith("token", { timezone: "Asia/Tehran" }),
    );

    await userEvent.click(screen.getByRole("button", { name: "فارسی" }));
    await waitFor(() => expect(client.update).toHaveBeenCalledWith("token", { language: "fa" }));
  });

  it("exports tenant data", async () => {
    const client = makeClient();
    renderSettings(client);

    await screen.findByRole("heading", { name: "Your data" });
    await userEvent.click(screen.getByRole("button", { name: "Export JSON" }));

    await waitFor(() => expect(client.exportData).toHaveBeenCalledWith("token", "json"));
  });

  it("requires the confirmation word before deleting", async () => {
    const client = makeClient();
    renderSettings(client);

    const confirmation = await screen.findByLabelText("Confirmation");
    const button = screen.getByRole("button", { name: "Delete my account" });
    expect(button).toBeDisabled();

    await userEvent.type(confirmation, "DELETE");
    expect(button).toBeEnabled();
    await userEvent.click(button);

    await waitFor(() => expect(client.deleteAccount).toHaveBeenCalledWith("token"));
    expect(await screen.findByText("Account deleted")).toBeInTheDocument();
  });
});

describe("about", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    document.documentElement.dir = "ltr";
    await i18n.changeLanguage("en");
  });

  it("shows the version, links and legal text", async () => {
    render(
      <MemoryRouter>
        <AboutScreen client={makeClient()} />
      </MemoryRouter>,
    );

    expect(await screen.findByText("1.0.0")).toBeInTheDocument();
    expect(screen.getByText("Documentation")).toBeInTheDocument();
    expect(screen.getByText("Not financial advice.")).toBeInTheDocument();
  });
});
