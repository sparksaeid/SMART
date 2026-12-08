import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../lib/i18n";
import { ReadyAuth } from "../test/auth";
import { AppRoutes } from "./router";
import { titleKey } from "./titles";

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

    expect(await screen.findByRole("heading", { name: "Home" })).toBeInTheDocument();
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

  it("lands on the deep-linked tab", async () => {
    renderAt("/backtest");

    expect(await screen.findByRole("heading", { name: "Backtest" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Backtest" })).toHaveAttribute("aria-current", "page");
  });

  it("opens the notification center from the header bell", async () => {
    renderAt("/");
    await screen.findByRole("heading", { name: "Home" });

    await userEvent.click(screen.getByRole("button", { name: "Notifications" }));

    expect(await screen.findByRole("heading", { name: "Notifications" })).toBeInTheDocument();
  });

  it("renders the notification settings route with a back control", async () => {
    renderAt("/notifications/preferences");

    expect(await screen.findByRole("heading", { name: "Notifications" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Back" })).toBeInTheDocument();
  });

  it("keeps the design route outside the tab shell", async () => {
    renderAt("/design");

    expect(
      await screen.findByRole("heading", { level: 1, name: "Design system" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "Primary navigation" }),
    ).not.toBeInTheDocument();
  });

  it("titles nested instance routes by their screen", () => {
    expect(titleKey("/instances/abc")).toBe("paper.screenTitle");
    expect(titleKey("/instances/abc/version")).toBe("versioning.screenTitle");
    expect(titleKey("/accounts/abc/stats")).toBe("stats.screenTitle");
  });
});
