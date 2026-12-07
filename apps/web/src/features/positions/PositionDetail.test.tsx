import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import i18n from "../../lib/i18n";
import { PositionDetail } from "./PositionDetail";
import type { CandlePoint, PositionUpdate } from "./types";

const POSITION: PositionUpdate = {
  position_id: "47572437",
  symbol: "EURUSD",
  side: "buy",
  volume: "0.01",
  open_price: "1.08299",
  current_price: "1.08310",
  stop_loss: "1.08000",
  take_profit: "1.09000",
  floating_pnl: "0.11",
  opened_at: "2026-12-07T08:30:00Z",
};

const CANDLES: CandlePoint[] = [
  {
    time: "2026-12-07T08:30:00Z",
    open: "1.08290",
    high: "1.08305",
    low: "1.08280",
    close: "1.08300",
  },
  {
    time: "2026-12-07T08:31:00Z",
    open: "1.08300",
    high: "1.08312",
    low: "1.08295",
    close: "1.08308",
  },
  {
    time: "2026-12-07T08:32:00Z",
    open: "1.08308",
    high: "1.08315",
    low: "1.08298",
    close: "1.08302",
  },
  {
    time: "2026-12-07T08:33:00Z",
    open: "1.08302",
    high: "1.08320",
    low: "1.08300",
    close: "1.08316",
  },
  {
    time: "2026-12-07T08:34:00Z",
    open: "1.08316",
    high: "1.08325",
    low: "1.08305",
    close: "1.08310",
  },
];

describe("PositionDetail", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the chart with entry, current, SL and TP markers", () => {
    render(<PositionDetail position={POSITION} candles={CANDLES} />);

    expect(
      screen.getByRole("img", { name: "EURUSD price chart with entry, stop loss and take profit" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("entry-line")).toBeInTheDocument();
    expect(screen.getByTestId("sl-line")).toBeInTheDocument();
    expect(screen.getByTestId("tp-line")).toBeInTheDocument();
    expect(screen.getByTestId("entry-marker")).toBeInTheDocument();
    expect(screen.getByTestId("current-marker")).toBeInTheDocument();
    expect(screen.getAllByText("1.08299").length).toBeGreaterThan(0);
    expect(screen.getAllByText("1.08310").length).toBeGreaterThan(0);
    expect(screen.getByText("1.08000")).toBeInTheDocument();
    expect(screen.getByText("1.09000")).toBeInTheDocument();
    expect(screen.getByText(/Opened/)).toBeInTheDocument();
  });

  it("keeps the chart LTR inside an RTL layout", () => {
    render(
      <div dir="rtl">
        <PositionDetail position={POSITION} candles={CANDLES} />
      </div>,
    );

    expect(screen.getByTestId("position-chart")).toHaveAttribute("dir", "ltr");
  });

  it("marks the chart as reduced-motion when the preference is set", () => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => ({
        matches: true,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    );
    render(<PositionDetail position={POSITION} candles={CANDLES} />);

    expect(screen.getByTestId("position-chart")).toHaveAttribute("data-reduced-motion", "true");
  });

  it("shows an empty chart message when candles are missing", () => {
    render(<PositionDetail position={POSITION} candles={[]} />);

    expect(screen.getByText("No price data for this position.")).toBeInTheDocument();
    expect(screen.queryByTestId("position-chart")).not.toBeInTheDocument();
  });
});
