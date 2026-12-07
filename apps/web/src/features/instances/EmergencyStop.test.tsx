import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import i18n from "../../lib/i18n";
import { EmergencyStop } from "./EmergencyStop";
import type { PaperClient } from "./types";

function client(): PaperClient {
  return {
    get: vi.fn(),
    events: vi.fn(),
    control: vi.fn(),
    eligibility: vi.fn(),
    acceptChecklist: vi.fn(),
    emergencyStop: vi.fn(async () => ({
      id: "i1",
      name: "Paper",
      status: "active",
      mode: "paper",
      paper_status: "paused" as const,
      virtual_balance: "10000",
      paper_started_at: null,
      flatten_requested: true,
    })),
  };
}

function renderStop(onChanged = vi.fn(), paper = client()) {
  return {
    onChanged,
    paper,
    ...render(<EmergencyStop client={paper} token="t" instanceId="i1" onChanged={onChanged} />),
  };
}

describe("EmergencyStop", () => {
  beforeEach(async () => {
    vi.useFakeTimers();
    await i18n.changeLanguage("en");
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("requires a full hold before offering the stop choice", async () => {
    const { onChanged, paper } = renderStop();
    const button = screen.getByRole("button", { name: "Hold to stop" });

    fireEvent.pointerDown(button);
    act(() => {
      vi.advanceTimersByTime(500);
    });
    fireEvent.pointerUp(button);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    fireEvent.pointerDown(button);
    act(() => {
      vi.advanceTimersByTime(1300);
    });
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Pause and flatten" }));
      await Promise.resolve();
    });
    expect(paper.emergencyStop).toHaveBeenCalledWith("t", "i1", "flatten", 1200);
    expect(onChanged).toHaveBeenCalled();
  });

  it("supports pause-only and renders in Persian", async () => {
    const { paper } = renderStop();
    fireEvent.pointerDown(screen.getByRole("button", { name: "Hold to stop" }));
    act(() => {
      vi.advanceTimersByTime(1300);
    });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Pause only" }));
      await Promise.resolve();
    });
    expect(paper.emergencyStop).toHaveBeenCalledWith("t", "i1", "pause", 1200);

    await i18n.changeLanguage("fa");
    render(<EmergencyStop client={client()} token="t" instanceId="i1" onChanged={vi.fn()} />);
    expect(screen.getAllByText("توقف اضطراری").length).toBeGreaterThanOrEqual(1);
    expect(
      screen.getAllByRole("button", { name: "برای توقف نگه دارید" }).length,
    ).toBeGreaterThanOrEqual(1);
  });
});
