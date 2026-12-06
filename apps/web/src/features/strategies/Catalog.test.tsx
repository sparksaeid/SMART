import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import i18n from "../../lib/i18n";
import { Catalog } from "./Catalog";
import { ITEM } from "./fixtures";
import type { StrategyClient } from "./types";

function makeClient(): StrategyClient {
  return {
    list: vi.fn(async () => ({ items: [ITEM] })),
    detail: vi.fn(),
    version: vi.fn(),
    createInstance: vi.fn(),
  };
}

describe("Catalog", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("renders the latest published card and opens the detail route", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    render(
      <MemoryRouter initialEntries={["/strategies"]}>
        <Routes>
          <Route path="/strategies" element={<Catalog client={client} token="token" />} />
          <Route path="/strategies/:key" element={<div>detail page</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Smart")).toBeInTheDocument();
    expect(screen.getByText("v1.1.0")).toBeInTheDocument();
    expect(
      screen.getByText("EMA crossover strategy with ATR risk management."),
    ).toBeInTheDocument();
    expect(client.list).toHaveBeenCalledWith("token");

    await user.click(screen.getByRole("link", { name: /Smart/ }));
    expect(screen.getByText("detail page")).toBeInTheDocument();
  });

  it("shows the draft-created banner from navigation state", async () => {
    render(
      <MemoryRouter initialEntries={[{ pathname: "/strategies", state: { created: true } }]}>
        <Catalog client={makeClient()} token="token" />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Draft created")).toBeInTheDocument();
  });
});
