import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../lib/i18n";
import { ReadyAuth } from "../test/auth";
import { AppRoutes } from "./router";

function renderApp() {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <ReadyAuth>
        <AppRoutes />
      </ReadyAuth>
    </MemoryRouter>,
  );
}

describe("i18n shell", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    document.documentElement.dir = "ltr";
    await i18n.changeLanguage("en");
  });

  it("switches to Persian and flips direction", async () => {
    renderApp();

    expect(await screen.findByRole("heading", { name: "Home" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "فارسی" }));

    expect(await screen.findByRole("heading", { name: "خانه" })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("fa");
    expect(document.documentElement.dir).toBe("rtl");
    expect(window.localStorage.getItem("smart.language")).toBe("fa");
  });

  it("switches back to English and restores LTR", async () => {
    renderApp();
    await screen.findByRole("heading", { name: "Home" });

    await userEvent.click(screen.getByRole("button", { name: "فارسی" }));
    await userEvent.click(screen.getByRole("button", { name: "English" }));

    expect(await screen.findByRole("heading", { name: "Home" })).toBeInTheDocument();
    expect(document.documentElement.dir).toBe("ltr");
    expect(window.localStorage.getItem("smart.language")).toBe("en");
  });
});
