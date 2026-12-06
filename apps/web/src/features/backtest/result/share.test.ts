import { describe, expect, it } from "vitest";

import { RESULT } from "./fixtures";
import { buildShareCard, shareFileName, shareMetrics } from "./share";

const LABELS = {
  title: "Smart backtest result",
  netProfit: "Net profit",
  returnLabel: "Return",
  maxDrawdown: "Max drawdown",
  winRate: "Win rate",
  trades: "Trades",
  finalEquity: "Final equity",
  footer: "Backtested on stored market data",
};

describe("share card", () => {
  it("parses the headline metrics from the stored summary", () => {
    const metrics = shareMetrics(RESULT.summary);
    expect(metrics).toEqual({
      symbol: "EURUSD",
      timeframe: "M15",
      netProfit: 133.77,
      returnPct: 1.3377,
      maxDrawdownPct: 0.5,
      winRate: 53.3333,
      trades: 15,
      finalEquity: 10133.77,
    });
    expect(shareFileName("run-123")).toBe("smart-run-123.png");
  });

  it("builds every headline and secondary row for the image", () => {
    const card = buildShareCard(RESULT.summary, LABELS, "en");
    expect(card.headline).toBe("+133.77 USD");
    expect(card.returnText).toBe("Return +1.34%");
    expect(card.rows).toEqual([
      { label: "Max drawdown", value: "-0.5%" },
      { label: "Win rate", value: "53.33%" },
      { label: "Trades", value: "15" },
      { label: "Final equity", value: "10,133.77 USD" },
    ]);
  });
});
