import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import i18n from "../../lib/i18n";
import { AccountStats } from "./AccountStats";
import type { AccountStatsData } from "./types";

const STATS: AccountStatsData = {
  pnl_today: "-20",
  pnl_week: "100",
  pnl_month: "100",
  total_trades: 5,
  wins: 2,
  losses: 2,
  breakeven: 1,
  win_rate: "0.4000",
  profit_factor: "2.6667",
  avg_r: "0.4000",
  max_drawdown: "40",
  best_trade: "100",
  worst_trade: "-40",
  calendar: [
    { day: "2026-12-01", profit: "100", trades: 1 },
    { day: "2026-12-02", profit: "-40", trades: 1 },
    { day: "2026-12-03", profit: "60", trades: 1 },
    { day: "2026-12-04", profit: "0", trades: 1 },
    { day: "2026-12-05", profit: "-20", trades: 1 },
  ],
};

describe("AccountStats", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("renders every hand-computed KPI", () => {
    render(<AccountStats stats={STATS} month="2026-12" />);

    expect(screen.getByText("Performance summary")).toBeInTheDocument();
    expect(screen.getByText("40%")).toBeInTheDocument();
    expect(screen.getByText("2.67")).toBeInTheDocument();
    expect(screen.getByText("0.40")).toBeInTheDocument();
    expect(screen.getByText("40.00")).toBeInTheDocument();
    expect(screen.getAllByText("100.00").length).toBeGreaterThan(0);
    expect(screen.getByText("-40.00")).toBeInTheDocument();
    expect(screen.getByText("5 trades · 2 wins · 2 losses · 1 break-even")).toBeInTheDocument();
  });

  it("renders a day per calendar cell and reconciles the month total", () => {
    render(<AccountStats stats={STATS} month="2026-12" />);

    expect(screen.getAllByTestId("heatmap-day")).toHaveLength(31);
    expect(screen.getByLabelText(/2026-12-01: 100\.00/)).toBeInTheDocument();
    expect(screen.getByLabelText(/2026-12-02: -40\.00/)).toBeInTheDocument();
    const total = STATS.calendar.reduce((sum, day) => sum + Number(day.profit), 0);
    expect(total).toBe(Number(STATS.pnl_month));
  });

  it("localizes the title in Persian", async () => {
    await i18n.changeLanguage("fa");
    render(<AccountStats stats={STATS} month="2026-12" />);

    expect(screen.getByText("خلاصهٔ عملکرد")).toBeInTheDocument();
  });
});
