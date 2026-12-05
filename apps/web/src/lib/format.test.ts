import { describe, expect, it } from "vitest";

import { formatDate, formatNumber } from "./format";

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
});
