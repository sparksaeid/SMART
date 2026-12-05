/** Notification center and preference component tests. */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../lib/i18n";
import { NotificationPreferencesScreen } from "./NotificationPreferencesScreen";
import { NotificationsScreen } from "./NotificationsScreen";
import { TYPE_GROUPS } from "./catalog";
import type {
  AppNotification,
  NotificationClient,
  NotificationPreferences,
  NotificationType,
} from "./types";

const TYPES = TYPE_GROUPS.flatMap((group) => group.types);

function notification(id: string, type: NotificationType, read = false): AppNotification {
  return {
    id,
    type,
    payload: {},
    created_at: "2026-12-05T20:00:00Z",
    deliver_after: null,
    read_at: read ? "2026-12-05T20:05:00Z" : null,
  };
}

function preferences(overrides: Partial<NotificationPreferences> = {}): NotificationPreferences {
  const types = Object.fromEntries(TYPES.map((type) => [type, true])) as Record<
    NotificationType,
    boolean
  >;
  const { types: overrideTypes, ...rest } = overrides;
  return {
    types: { ...types, ...(overrideTypes ?? {}) },
    quiet_hours_enabled: false,
    quiet_hours_start: null,
    quiet_hours_end: null,
    ...rest,
  };
}

const ITEMS = [
  notification("n1", "backtest_finished"),
  notification("n2", "position_opened", true),
];

function makeClient(overrides: Partial<NotificationClient> = {}) {
  const current = preferences();
  return {
    list: vi.fn<NotificationClient["list"]>(async () => ({
      items: ITEMS,
      unread_count: 1,
    })),
    markRead: vi.fn<NotificationClient["markRead"]>(async (_token, id) => ({
      ...ITEMS[0],
      id,
      read_at: "2026-12-05T20:10:00Z",
    })),
    markAllRead: vi.fn<NotificationClient["markAllRead"]>(async () => ({ updated: 1 })),
    getPreferences: vi.fn<NotificationClient["getPreferences"]>(async () => current),
    updatePreferences: vi.fn<NotificationClient["updatePreferences"]>(async (_token, update) => ({
      ...current,
      ...update,
      types: { ...current.types, ...(update.types ?? {}) },
    })),
    ...overrides,
  };
}

function renderList(client: NotificationClient) {
  return render(
    <MemoryRouter>
      <NotificationsScreen client={client} token="token" />
    </MemoryRouter>,
  );
}

function renderPreferences(client: NotificationClient) {
  return render(
    <MemoryRouter>
      <NotificationPreferencesScreen client={client} token="token" />
    </MemoryRouter>,
  );
}

describe("notification center", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    document.documentElement.dir = "ltr";
    await i18n.changeLanguage("en");
  });

  it("lists notifications and marks one read on tap", async () => {
    const client = makeClient();
    renderList(client);

    expect(await screen.findByText("Backtest finished")).toBeInTheDocument();
    expect(screen.getByText("Position opened")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Backtest finished/ }));
    await waitFor(() => expect(client.markRead).toHaveBeenCalledWith("token", "n1"));
  });

  it("marks everything read", async () => {
    const client = makeClient();
    renderList(client);

    await screen.findByText("Backtest finished");
    await userEvent.click(screen.getByRole("button", { name: "Mark all read" }));

    await waitFor(() => expect(client.markAllRead).toHaveBeenCalledWith("token"));
    expect(await screen.findByText("All caught up")).toBeInTheDocument();
  });

  it("shows the designed empty state", async () => {
    const client = makeClient({
      list: vi.fn<NotificationClient["list"]>(async () => ({
        items: [],
        unread_count: 0,
      })),
    });
    renderList(client);

    expect(await screen.findByText("No notifications yet")).toBeInTheDocument();
  });

  it("shows a retryable error state", async () => {
    const client = makeClient({
      list: vi.fn<NotificationClient["list"]>(async () => {
        throw new Error("offline");
      }),
    });
    renderList(client);

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load notifications");
  });
});

describe("notification preferences", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    document.documentElement.dir = "ltr";
    await i18n.changeLanguage("en");
  });

  it("toggles a notification type", async () => {
    const client = makeClient();
    renderPreferences(client);

    const toggle = await screen.findByRole("switch", { name: "Position opened" });
    expect(toggle).toHaveAttribute("aria-checked", "true");

    await userEvent.click(toggle);

    await waitFor(() =>
      expect(client.updatePreferences).toHaveBeenCalledWith("token", {
        types: { position_opened: false },
      }),
    );
    await waitFor(() => expect(toggle).toHaveAttribute("aria-checked", "false"));
  });

  it("enables quiet hours with safe default times", async () => {
    const client = makeClient();
    renderPreferences(client);

    const toggle = await screen.findByRole("switch", { name: "Quiet hours" });
    await userEvent.click(toggle);

    await waitFor(() =>
      expect(client.updatePreferences).toHaveBeenCalledWith("token", {
        quiet_hours_enabled: true,
        quiet_hours_start: "22:00",
        quiet_hours_end: "07:00",
      }),
    );
    expect(await screen.findByLabelText("Start")).toHaveValue("22:00");
    expect(screen.getByLabelText("End")).toHaveValue("07:00");
  });

  it("shows a retryable error state", async () => {
    const client = makeClient({
      getPreferences: vi.fn<NotificationClient["getPreferences"]>(async () => {
        throw new Error("offline");
      }),
    });
    renderPreferences(client);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not load notification settings",
    );
  });
});
