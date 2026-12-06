import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import i18n from "../../lib/i18n";
import { Detail } from "./Detail";
import { DETAIL, versionDetail } from "./fixtures";
import type { StrategyClient } from "./types";

function makeClient(): StrategyClient {
  return {
    list: vi.fn(),
    detail: vi.fn(async () => DETAIL),
    version: vi.fn(async () =>
      versionDetail({
        version: "1.0.0",
        changelog: { en: "Older changes.", fa: "تغییرهای قبلی." },
      }),
    ),
    createInstance: vi.fn(),
  };
}

function renderDetail(client: StrategyClient) {
  return render(
    <MemoryRouter initialEntries={["/strategies/smart"]}>
      <Routes>
        <Route
          path="/strategies/:key"
          element={<Detail client={client} token="token" strategyKey="smart" />}
        />
        <Route path="/strategies/:key/:version/setup" element={<div>setup page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Detail", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows the latest changelog, disclaimer and version history", async () => {
    renderDetail(makeClient());

    expect(await screen.findByText("Latest changes.")).toBeInTheDocument();
    expect(screen.getByText(/Trading leveraged products/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "v1.0.0" })).toBeInTheDocument();
  });

  it("loads another published version and opens setup", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderDetail(client);

    await user.click(await screen.findByRole("button", { name: "v1.0.0" }));
    expect(await screen.findByText("Older changes.")).toBeInTheDocument();
    expect(client.version).toHaveBeenCalledWith("token", "smart", "1.0.0", "en");

    await user.click(screen.getByRole("button", { name: "Use this version" }));
    expect(screen.getByText("setup page")).toBeInTheDocument();
  });
});
