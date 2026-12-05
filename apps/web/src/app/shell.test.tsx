import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../lib/i18n";
import { ReadyAuth } from "../test/auth";
import { AppRoutes } from "./router";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ReadyAuth>
        <AppRoutes />
      </ReadyAuth>
    </MemoryRouter>,
  );
}

describe("mini app shell", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    await i18n.changeLanguage("en");
  });

  it("renders five tabs and navigates with the back control", async () => {
    renderAt("/");

    expect(screen.getByRole("heading", { name: "Home" })).toBeInTheDocument();
    const navigation = screen.getByRole("navigation", { name: "Primary navigation" });
    expect(within(navigation).getAllByRole("link")).toHaveLength(5);

    await userEvent.click(within(navigation).getByRole("link", { name: "Positions" }));

    expect(await screen.findByRole("heading", { name: "Positions" })).toBeInTheDocument();
    expect(within(navigation).getByRole("link", { name: "Positions" })).toHaveAttribute(
      "aria-current",
      "page",
    );

    await userEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(await screen.findByRole("heading", { name: "Home" })).toBeInTheDocument();
  });

  it("lands on the deep-linked tab", () => {
    renderAt("/backtest");

    expect(screen.getByRole("heading", { name: "Backtest" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Backtest" })).toHaveAttribute("aria-current", "page");
  });

  it("opens the notification center from the header bell", async () => {
    renderAt("/");

    await userEvent.click(screen.getByRole("button", { name: "Notifications" }));

    expect(await screen.findByRole("heading", { name: "Notifications" })).toBeInTheDocument();
  });

  it("renders the notification settings route with a back control", () => {
    renderAt("/notifications/preferences");

    expect(screen.getByRole("heading", { name: "Notifications" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Back" })).toBeInTheDocument();
  });

  it("keeps the design route outside the tab shell", () => {
    renderAt("/design");

    expect(screen.getByRole("heading", { level: 1, name: "Design system" })).toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "Primary navigation" }),
    ).not.toBeInTheDocument();
  });
});
