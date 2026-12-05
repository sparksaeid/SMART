import { describe, expect, it } from "vitest";

import { formatDate, formatDateTime, formatNumber, formatTimeOfDay } from "./format";

describe("locale formatting", () => {
  it("formats English numbers with Latin digits", () => {
    expect(formatNumber(12_345.67, "en")).toBe("12,345.67");
  });

  it("formats Persian numbers with Persian digits", () => {
    expect(formatNumber(12_345.67, "fa")).toContain("۱۲");
  });

  it("formats a stable UTC date", () => {
    const date = new Date("2026-12-05T00:00:00Z");
    expect(formatDate(date, "en")).toContain("2026");
    expect(formatDate(date, "fa").length).toBeGreaterThan(0);
  });

  it("formats date and time in the selected timezone", () => {
    const date = new Date("2026-12-05T20:00:00Z");
    expect(formatDateTime(date, "en", "Asia/Tehran")).toContain("2026");
    expect(formatDateTime(date, "fa", "Asia/Tehran").length).toBeGreaterThan(0);
  });

  it("formats a time of day with locale digits", () => {
    expect(formatTimeOfDay("07:30", "en")).toBe("07:30");
    expect(formatTimeOfDay("22:05", "fa")).toBe("۲۲:۰۵");
  });
});
