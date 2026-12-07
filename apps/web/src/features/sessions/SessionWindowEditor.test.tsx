import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import i18n from "../../lib/i18n";
import { SessionWindowEditor } from "./SessionWindowEditor";
import type { SessionConfig } from "./types";

function empty(): SessionConfig {
  return { timezone: "UTC", windows: {} };
}

describe("SessionWindowEditor", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("adds a window and edits start, end and close semantics", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const { rerender } = render(<SessionWindowEditor config={empty()} onChange={onChange} />);

    await user.click(screen.getByRole("button", { name: "Add window" }));
    expect(onChange).toHaveBeenLastCalledWith({
      timezone: "UTC",
      windows: { 0: [{ start: "09:00", end: "17:00", close_positions: false }] },
    });

    const next = onChange.mock.calls.at(-1)?.[0] as SessionConfig;
    rerender(<SessionWindowEditor config={next} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Start"), { target: { value: "10:00" } });
    expect(onChange.mock.calls.at(-1)?.[0].windows[0][0].start).toBe("10:00");

    fireEvent.change(screen.getByLabelText("End"), { target: { value: "18:00" } });
    expect(onChange.mock.calls.at(-1)?.[0].windows[0][0].end).toBe("18:00");

    await user.click(screen.getByRole("switch"));
    expect(onChange.mock.calls.at(-1)?.[0].windows[0][0].close_positions).toBe(true);
  });

  it("adds a window to the selected weekday and removes it", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const { rerender } = render(<SessionWindowEditor config={empty()} onChange={onChange} />);

    await user.click(screen.getByRole("button", { name: "Tue" }));
    await user.click(screen.getByRole("button", { name: "Add window" }));
    expect(onChange.mock.calls.at(-1)?.[0].windows[1]).toHaveLength(1);

    const next = onChange.mock.calls.at(-1)?.[0] as SessionConfig;
    rerender(<SessionWindowEditor config={next} onChange={onChange} />);
    await user.click(screen.getByRole("button", { name: "Remove" }));
    expect(onChange.mock.calls.at(-1)?.[0].windows[1]).toBeUndefined();
  });

  it("renders in Persian", async () => {
    await i18n.changeLanguage("fa");
    render(<SessionWindowEditor config={empty()} onChange={vi.fn()} />);

    expect(screen.getByText("ویرایش پنجره‌ها")).toBeInTheDocument();
    expect(screen.getByText("برای این روز پنجره‌ای نیست.")).toBeInTheDocument();
  });
});
