import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import i18n from "../lib/i18n";
import { App } from "./App";

describe("i18n foundation", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    await i18n.changeLanguage("en");
  });

  it("switches to Persian and flips direction", async () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: "Smart is getting ready" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "فارسی" }));

    expect(
      await screen.findByRole("heading", { name: "Smart در حال آماده‌شدن است" }),
    ).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("fa");
    expect(document.documentElement.dir).toBe("rtl");
    expect(window.localStorage.getItem("smart.language")).toBe("fa");
  });

  it("switches back to English and restores LTR", async () => {
    render(<App />);

    await userEvent.click(screen.getByRole("button", { name: "فارسی" }));
    await userEvent.click(screen.getByRole("button", { name: "English" }));

    expect(
      await screen.findByRole("heading", { name: "Smart is getting ready" }),
    ).toBeInTheDocument();
    expect(document.documentElement.dir).toBe("ltr");
    expect(window.localStorage.getItem("smart.language")).toBe("en");
  });
});
