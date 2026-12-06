import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TEST_PRESETS, TEST_SCHEMA } from "./fixtures";
import { useSchemaForm } from "./useSchemaForm";

function setup(initialValues = {}) {
  return renderHook(() =>
    useSchemaForm({
      schema: TEST_SCHEMA,
      initialValues,
      presets: TEST_PRESETS,
    }),
  );
}

describe("useSchemaForm", () => {
  it("resolves schema defaults and explicit initial values", () => {
    const { result } = setup({ fast_ema: 50 });

    expect(result.current.values.fast_ema).toBe(50);
    expect(result.current.values.risk).toBe(1);
    expect(result.current.values.enabled).toBe(true);
    expect(result.current.values.symbols).toEqual(["EURUSD"]);
    expect(result.current.diff).toEqual([]);
    expect(result.current.isValid).toBe(true);
  });

  it("reports numeric, enum and time-range errors", () => {
    const { result } = setup();

    act(() => result.current.setValue("fast_ema", 1));
    expect(result.current.errors.fast_ema).toEqual({ code: "minimum", minimum: 2 });

    act(() => result.current.setValue("fast_ema", 250));
    expect(result.current.errors.fast_ema).toEqual({ code: "maximum", maximum: 200 });

    act(() => result.current.setValue("fast_ema", 2.5));
    expect(result.current.errors.fast_ema?.code).toBe("integer");

    act(() => result.current.setValue("direction", "sideways"));
    expect(result.current.errors.direction?.code).toBe("invalid");

    act(() => result.current.setValue("session", { start: "25:00", end: "17:00" }));
    expect(result.current.errors.session?.code).toBe("time");
    expect(result.current.isValid).toBe(false);
  });

  it("tracks dirty fields and resets to the baseline", () => {
    const { result } = setup();

    act(() => {
      result.current.setValue("risk", 2);
      result.current.setValue("enabled", false);
    });
    expect([...result.current.diff].sort()).toEqual(["enabled", "risk"]);

    act(() => result.current.reset());
    expect(result.current.diff).toEqual([]);
    expect(result.current.values.risk).toBe(1);
  });

  it("applies presets over the baseline", () => {
    const { result } = setup();

    act(() => result.current.applyPreset(TEST_PRESETS[0]));

    expect(result.current.values.fast_ema).toBe(10);
    expect(result.current.values.risk).toBe(2);
    expect(result.current.values.direction).toBe("short");
    expect([...result.current.diff].sort()).toEqual(["direction", "fast_ema", "risk"]);
  });
});
