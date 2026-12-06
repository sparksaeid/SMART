import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import i18n from "../../lib/i18n";
import { SchemaForm } from "./SchemaForm";
import { TEST_PRESETS, TEST_SCHEMA } from "./fixtures";

function renderForm(onSubmit = vi.fn()) {
  return {
    onSubmit,
    ...render(<SchemaForm schema={TEST_SCHEMA} presets={TEST_PRESETS} onSubmit={onSubmit} />),
  };
}

describe("SchemaForm", () => {
  beforeEach(async () => {
    document.documentElement.dir = "ltr";
    await i18n.changeLanguage("en");
  });

  it("renders every widget with localized labels", () => {
    renderForm();

    expect(screen.getByLabelText("Fast EMA")).toHaveAttribute("type", "number");
    expect(screen.getByLabelText("Risk")).toHaveAttribute("type", "range");
    expect(screen.getByRole("switch", { name: "Enabled" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Direction" })).toBeInTheDocument();
    expect(screen.getByLabelText("Mode")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Symbols" })).toBeInTheDocument();
    expect(screen.getByLabelText("Start")).toHaveAttribute("type", "time");
    expect(screen.getByLabelText("End")).toHaveAttribute("type", "time");
    expect(screen.getByLabelText("Note")).toHaveAttribute("type", "text");
  });

  it("blocks Save while a required value is invalid", async () => {
    const user = userEvent.setup();
    renderForm();
    const save = screen.getByRole("button", { name: "Save" });
    expect(save).toBeDisabled();

    await user.clear(screen.getByLabelText("Note"));

    expect(screen.getByText("This field is required.")).toBeInTheDocument();
    expect(save).toBeDisabled();

    await user.type(screen.getByLabelText("Note"), "updated");
    expect(screen.queryByText("This field is required.")).not.toBeInTheDocument();
    expect(save).toBeEnabled();
  });

  it("applies presets, shows the diff and submits the values", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderForm();

    await user.click(screen.getByRole("button", { name: "Aggressive" }));
    expect(screen.getByLabelText("Fast EMA")).toHaveValue(10);
    expect(screen.getByRole("button", { name: "3 changes" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "3 changes" }));
    expect(screen.getByText("Unsaved changes")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit.mock.calls[0][0]).toMatchObject({
      fast_ema: 10,
      risk: 2,
      direction: "short",
    });
  });

  it("filters by localized label and renders in RTL", async () => {
    const user = userEvent.setup();
    document.documentElement.dir = "rtl";
    await i18n.changeLanguage("fa");
    renderForm();

    expect(screen.getByLabelText("EMA سریع")).toBeInTheDocument();
    await user.type(screen.getByLabelText("جست‌وجوی فیلدها"), "ریسک");

    expect(screen.getByLabelText("ریسک")).toBeInTheDocument();
    expect(screen.queryByLabelText("EMA سریع")).not.toBeInTheDocument();
    expect(document.documentElement.dir).toBe("rtl");
  });
});
