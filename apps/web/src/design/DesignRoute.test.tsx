import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import i18n from "../lib/i18n";
import { DesignRoute } from "./DesignRoute";

describe("design system route", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    document.documentElement.dataset.theme = "dark";
    await i18n.changeLanguage("en");
  });

  it("renders the base components and toggles the theme", async () => {
    render(<DesignRoute />);

    expect(screen.getByRole("heading", { level: 1, name: "Design system" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Primary" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Overview" })).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Backtest progress: 64%" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Toggle theme" }));

    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("switches to Persian and flips direction", async () => {
    render(<DesignRoute />);

    await userEvent.click(screen.getByRole("button", { name: "فارسی" }));

    expect(
      await screen.findByRole("heading", { level: 1, name: "سیستم طراحی" }),
    ).toBeInTheDocument();
    expect(document.documentElement.dir).toBe("rtl");
  });
});
