import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import i18n from "../../lib/i18n";
import { InstanceSetup } from "./InstanceSetup";
import { versionDetail } from "./fixtures";
import type { StrategyClient, StrategyInstance } from "./types";

const INSTANCE: StrategyInstance = {
  id: "instance-1",
  name: "Smart 1.0.0",
  strategy_key: "smart",
  version: "1.0.0",
  params: { lookback: 30, enabled: true },
  symbols: ["EURUSD"],
  timeframe: "M15",
  status: "draft",
  created_at: "2026-12-06T12:00:00Z",
};

function makeClient(): StrategyClient {
  return {
    list: vi.fn(),
    detail: vi.fn(),
    version: vi.fn(async () => versionDetail({ version: "1.0.0" })),
    createInstance: vi.fn<StrategyClient["createInstance"]>(async () => INSTANCE),
  };
}

function renderSetup(client: StrategyClient) {
  return render(
    <MemoryRouter initialEntries={["/strategies/smart/1.0.0/setup"]}>
      <Routes>
        <Route
          path="/strategies/:key/:version/setup"
          element={
            <InstanceSetup client={client} token="token" strategyKey="smart" version="1.0.0" />
          }
        />
        <Route path="/strategies" element={<div>catalog page</div>} />
        <Route path="/instances/:instanceId" element={<div>paper page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("InstanceSetup", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("renders execution fields, the schema and the disclaimer", async () => {
    renderSetup(makeClient());

    expect(await screen.findByText("Set up Smart")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Symbols" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Timeframe" })).toBeInTheDocument();
    expect(screen.getByLabelText("Lookback")).toBeInTheDocument();
    expect(screen.queryByRole("switch", { name: "Enabled" })).toBeInTheDocument();
    expect(screen.getByText(/Trading leveraged products/)).toBeInTheDocument();
  });

  it("creates a draft pinned to the version with the edited values", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderSetup(client);

    const lookback = await screen.findByLabelText("Lookback");
    await user.clear(lookback);
    await user.type(lookback, "30");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(client.createInstance).toHaveBeenCalledTimes(1));
    expect(client.createInstance).toHaveBeenCalledWith(
      "token",
      expect.objectContaining({
        strategy_key: "smart",
        version: "1.0.0",
        symbols: ["EURUSD"],
        timeframe: "M15",
        params: expect.objectContaining({ lookback: 30, enabled: true }),
      }),
    );
    expect(await screen.findByText("paper page")).toBeInTheDocument();
  });
});
