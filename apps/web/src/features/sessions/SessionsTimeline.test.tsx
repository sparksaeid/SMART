import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import i18n from "../../lib/i18n";
import { SessionsTimeline } from "./SessionsTimeline";
import type { SessionConfig } from "./types";

const MONDAY_10 = new Date("2026-12-07T10:30:00Z");

function config(windows: SessionConfig["windows"]): SessionConfig {
  return { timezone: "UTC", windows };
}

describe("SessionsTimeline", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("renders a weekday timeline, active window and current marker", () => {
    render(
      <SessionsTimeline
        config={config({ 0: [{ start: "08:00", end: "12:00", close_positions: false }] })}
        now={MONDAY_10}
      />,
    );

    expect(screen.getByText("Open now")).toBeInTheDocument();
    expect(screen.getByText("08:00 – 12:00")).toBeInTheDocument();
    expect(screen.getAllByRole("img")).toHaveLength(7);
    expect(screen.getByRole("img", { name: "Mon timeline" })).toBeInTheDocument();
    expect(screen.getByText("Current time")).toBeInTheDocument();
  });

  it("marks overlapping windows and closed time", () => {
    render(
      <SessionsTimeline
        config={config({
          0: [
            { start: "08:00", end: "12:00", close_positions: false },
            { start: "09:00", end: "13:00", close_positions: true },
          ],
        })}
        now={MONDAY_10}
      />,
    );
    expect(screen.getAllByText("Overlap").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Block entries only")).toBeInTheDocument();

    render(
      <SessionsTimeline
        config={config({ 0: [{ start: "08:00", end: "12:00", close_positions: false }] })}
        now={new Date("2026-12-07T13:00:00Z")}
      />,
    );
    expect(screen.getAllByText("Closed now").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("You are outside a trading window right now.")).toBeInTheDocument();
  });

  it("localizes the timeline in Persian", async () => {
    await i18n.changeLanguage("fa");
    render(
      <SessionsTimeline
        config={config({ 0: [{ start: "08:00", end: "12:00", close_positions: false }] })}
        now={MONDAY_10}
      />,
    );

    expect(screen.getByText("اکنون باز")).toBeInTheDocument();
    expect(screen.getByText("دوشنبه")).toBeInTheDocument();
    expect(screen.getByText("پنجره فعال")).toBeInTheDocument();
  });
});
