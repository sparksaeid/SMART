import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import i18n from "../../lib/i18n";
import { NewsScreen } from "./NewsScreen";
import type { NewsClient, NewsEvent, NewsHealth } from "./types";

const NOW = new Date("2026-12-08T12:00:00Z");

const EVENTS: NewsEvent[] = [
  {
    id: "e1",
    event_id: "cpi",
    time_utc: "2026-12-08T13:30:00Z",
    currency: "USD",
    impact: "high",
    title: "US CPI",
    forecast: "2.0%",
    previous: "1.9%",
    actual: null,
    revision: 1,
    affects: true,
  },
  {
    id: "e2",
    event_id: "gdp",
    time_utc: "2026-12-08T15:00:00Z",
    currency: "EUR",
    impact: "medium",
    title: "EU GDP",
    forecast: null,
    previous: null,
    actual: null,
    revision: 1,
    affects: false,
  },
];

const HEALTH: NewsHealth = {
  status: "healthy",
  event_count: 2,
  last_attempt_at: "2026-12-08T11:50:00Z",
  last_success_at: "2026-12-08T11:50:00Z",
  last_error: null,
};

function makeClient(overrides: Partial<NewsClient> = {}): NewsClient {
  return {
    list: vi.fn(async () => ({ items: EVENTS })),
    health: vi.fn(async () => HEALTH),
    ...overrides,
  };
}

function renderScreen(client: NewsClient) {
  return render(<NewsScreen client={client} token="token" initialNow={NOW} showFilter={false} />);
}

describe("NewsScreen", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows the day timeline, affects badge and countdown", async () => {
    renderScreen(makeClient());

    expect((await screen.findAllByText("US CPI")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("EU GDP")).toBeInTheDocument();
    expect(screen.getByText("Affects me")).toBeInTheDocument();
    expect(screen.getByText("01:30:00")).toBeInTheDocument();
    expect(screen.getAllByText("High").length).toBeGreaterThanOrEqual(1);
  });

  it("sends impact, currency and affects filters to the API", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);
    await screen.findAllByText("US CPI");

    await user.click(screen.getByRole("button", { name: "High" }));
    await waitFor(() =>
      expect(client.list).toHaveBeenLastCalledWith(
        "token",
        expect.objectContaining({ impact: "high" }),
      ),
    );

    await user.click(screen.getByRole("button", { name: "USD" }));
    await waitFor(() =>
      expect(client.list).toHaveBeenLastCalledWith(
        "token",
        expect.objectContaining({ currency: "USD" }),
      ),
    );

    await user.click(screen.getByRole("switch", { name: "Affects my instances" }));
    await waitFor(() =>
      expect(client.list).toHaveBeenLastCalledWith(
        "token",
        expect.objectContaining({ affectsOnly: true }),
      ),
    );
  });

  it("warns when the calendar is degraded and renders in Persian", async () => {
    renderScreen(
      makeClient({
        health: vi.fn<NewsClient["health"]>(async () => ({
          ...HEALTH,
          status: "degraded",
        })),
      }),
    );
    expect(await screen.findByText("Calendar sync failed")).toBeInTheDocument();

    await i18n.changeLanguage("fa");
    renderScreen(makeClient());
    expect(await screen.findByText("تقویم اقتصادی")).toBeInTheDocument();
    expect(screen.getAllByText("US CPI").length).toBeGreaterThanOrEqual(1);
  });
});
